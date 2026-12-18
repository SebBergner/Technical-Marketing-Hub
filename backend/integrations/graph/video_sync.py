"""The "Demo Video" library, indexed as a source of its own.

Where it comes from: the Brightcove Gallery migration (docs/brightcove-
migration-plan.md) writes one document set per video into "Demo Video" on
EXT-TDD, with the video file inside it. Seb and Elio want the library to hold
demo videos from other places later too, so nothing here is Brightcove-only.

Decisions this module carries (Liwei):

* **A separate source** (2026-09-28): its own mirror file,
  `mirror/demo_video.json`, so the Demo Catalog's mirror and its shrink guard
  are untouched. `source` on the asset still says "sharepoint", because that
  is where it lives and what the page does today for SharePoint -- no new
  badge appears (all source badges are to go, brief §15).
* **Product = the `HubProducts` column** (2026-09-29): the Product filter and
  the left nav's counts come from it. The managed-metadata `Product` column
  holds PTC's full taxonomy; anything in it outside HubProducts (ThingWorx,
  Vuforia...) is searchable only, and never a product here. That also keeps
  the divested-product rule (taxonomy.is_excluded), which judges `products`,
  from hiding a video over a product it merely mentions.
* **Video Type = the `VideoType` column**, whose five values the Hub uses
  as they are (brief §15; backend.models.VideoType).

What counts as a video asset: a top-level folder whose Demo Type is a known
type. The migration writes Demo Type LAST, after the file is uploaded, so a
folder still being migrated is not listed half-done.

Every run reads the whole library. At a few hundred folders that is a couple
of delta pages and one children listing -- seconds -- and it avoids keeping a
second delta cursor in step.

**GXC Video** (Liwei, 2026-10-29) is a second library of the same shape,
read the same way into a mirror of its own (`gxc_video`, ids "gxc-"). Its
demos exist on the Hub only for "Access GXC videos" (json_repo drops them at
the funnel for anyone else); SharePoint restricts the library itself.
Its ids are not made from the title but from the folder (B10, 2026-11-03,
`gxc_id`): knowing a video's name must not be enough to spell its link.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import logging
import os
from dataclasses import dataclass, field

from backend.config import settings

from backend.integrations.graph.client import GraphClient, SiteRef
from backend.integrations.graph.sync import _latest_per_item, _relative_path, _with_fields
from backend.integrations.sync_report import report
from backend.models import Asset, video_type
from backend.services import sharepoint_mapping as m
from backend.clock import utcnow

log = logging.getLogger(__name__)

@dataclass(frozen=True)
class VideoLibrary:
    """One library of single videos the Hub indexes."""
    #: The mirror file's name. Not what the UI sees: assets say "sharepoint".
    source: str
    #: Asset ids get this prefix, so a video can never take a Demo Catalog
    #: kit's slug, nor another library's. Ids are shared links and are never
    #: reused (json_repo identity), and libraries can hold folders with the
    #: same name.
    id_prefix: str
    #: The setting that names the library; blank switches it off.
    setting: str
    #: Its demos are for "Access GXC videos" only.
    gxc: bool = False

    @property
    def name(self) -> str | None:
        return (getattr(settings, self.setting) or "").strip() or None


DEMO_VIDEO = VideoLibrary("demo_video", "video-", "graph_video_library")
GXC_VIDEO = VideoLibrary("gxc_video", "gxc-", "graph_gxc_library", gxc=True)
LIBRARIES = (DEMO_VIDEO, GXC_VIDEO)

SOURCE_SYSTEM = DEMO_VIDEO.source
ID_PREFIX = DEMO_VIDEO.id_prefix


#: For a GXC id made on a developer's machine, where no key is set.
_DEV_GXC_KEY = "tmh-local-development-only"
#: Base32 characters in a GXC id after "gxc-": 80 bits, lower case, so the
#: id stays inside the slug alphabet ([a-z0-9-]) every route expects.
GXC_ID_LENGTH = 16


class MissingGxcKey(RuntimeError):
    """GXC_ID_KEY is not set on an Azure slot."""


def gxc_key() -> bytes:
    """GXC_ID_KEY, or the development key off Azure (see gxc_id). The GXC
    share links (backend/gxc_shares.py) derive their own key from it."""
    key = (settings.gxc_id_key or "").strip()
    if not key:
        if os.environ.get("WEBSITE_HOSTNAME"):
            raise MissingGxcKey("GXC_ID_KEY is not set on this slot, so GXC Video "
                                "cannot be indexed (see docs/SWAP-CHECKLIST.md)")
        key = _DEV_GXC_KEY
    return key.encode()


def gxc_id(folder_id: str) -> str:
    """A GXC video's id (B10, 2026-11-03): an HMAC-SHA256 of its SharePoint
    folder's item id under GXC_ID_KEY, so it cannot be guessed from the
    title or derived from another slot's ids, and needs no table to keep.
    A folder moved into _Archive keeps its item id, and so its id; a folder
    deleted and made again gets a new one.

    On Azure (WEBSITE_HOSTNAME) the key must be set: a fallback there would
    mint ids that change, breaking every link, the day the key is added."""
    digest = hmac.new(gxc_key(), folder_id.encode(), hashlib.sha256).digest()
    code = base64.b32encode(digest).decode().lower()[:GXC_ID_LENGTH]
    return GXC_VIDEO.id_prefix + code


def library_of(asset_id: str) -> VideoLibrary | None:
    """The video library an asset id belongs to; None for anything else."""
    return next((lib for lib in LIBRARIES if asset_id.startswith(lib.id_prefix)), None)
#: Below this many indexed videos the shrink guard stands aside. The guard
#: catches a partial read mistaken for a full one; while the library holds a
#: handful of test items, emptying it on purpose (Liwei, 2026-09-29: the tests
#: are deleted before the real migration) is the likelier event.
SHRINK_GUARD_FROM = 20

#: Internal column names on "Demo Video", read 2026-09-29 from the library.
COLUMNS = {
    "demo_type": ("Demo_x0020_Type",),
    "segment": ("Segment",),
    "language": ("Language", "Language0"),
    "hub_products": ("HubProducts",),
    "product": ("Product",),
    "description": ("DocumentSetDescription", "Description"),
    "long_description": ("LongDescription",),
    "video_type": ("VideoType",),
    "video_subtype": ("VideoSubtype",),
    "named_customer": ("NamedCustomer",),
    "gallery": ("Gallery",),
    "gallery_section": ("GallerySection",),
    "brightcove_id": ("BrightcoveID",),
    "original_publish_date": ("OriginalPublishDate",),
    "customer_facing": ("Customer_x0020_Facing",),
    "has_audio": ("Contains_x0020_Audio",),
    # Who submitted a video made through the Hub (upload_targets.SUBMITTED_COLUMN).
    "submitted_by": ("submitted_by",),
    "demo_owner": ("DemoOwner",),
    "demo_owner_name": ("DemoOwnerName",),
    "product_version": ("Product_x0020_Version",),
    # The Consensus demo this video is (services/consensus_link.py,
    # 2026-11-29). Not "Consensus ID": nobody has said what that one holds.
    "consensus_uuid": ("ConsensusUUID",),
}


def _field(fields: dict, key: str):
    for name in COLUMNS[key]:
        if fields.get(name) not in (None, "", []):
            return fields[name]
    return None


@dataclass
class VideoSyncResult:
    assets: int = 0
    resources: int = 0
    #: Top-level folders without a known Demo Type: still being migrated, or
    #: not a demo.
    skipped_no_demo_type: int = 0
    orphan_files: int = 0
    library: str | None = None
    #: Videos given their Brightcove poster as thumbnail; None when Brightcove
    #: is not configured here, so "not looked up" never reads as "none found".
    posters: int | None = None
    #: Videos given their main video's own SharePoint picture (add_frames).
    frames: int = 0
    #: asset id -> its main video's webUrl, gathered by build_assets for
    #: add_frames. Not reported.
    frame_urls: dict[str, str] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)
    source: str = SOURCE_SYSTEM

    def as_dict(self) -> dict:
        return report(
            self.source,
            unchanged=False,
            indexed=self.assets,
            examined=self.assets + self.skipped_no_demo_type,
            skipped={"no_demo_type": self.skipped_no_demo_type},
            details={"library": self.library, "resources": self.resources,
                     "orphan_files": self.orphan_files, "posters": self.posters,
                     "frames": self.frames,
                     "errors": self.errors},
        )


def _search_text(fields: dict, hub_products: list[str]) -> str | None:
    """What a search should find that no displayed field says."""
    own = {p.lower() for p in hub_products}
    other_products = [p for p in m.parse_lookup(_field(fields, "product"))
                      if p.lower() not in own]
    parts = [m.clean_text(_field(fields, "long_description")),
             *other_products,
             m.clean_text(_field(fields, "video_type")),
             m.clean_text(_field(fields, "video_subtype")),
             m.clean_text(_field(fields, "gallery")),
             m.clean_text(_field(fields, "gallery_section"))]
    text = " ".join(p for p in parts if p)
    return text or None


def build_assets(items: list[dict], library: VideoLibrary = DEMO_VIDEO,
                 ) -> tuple[list[Asset], VideoSyncResult]:
    """Top-level folders with a Demo Type become assets; files below are theirs."""
    result = VideoSyncResult(source=library.source)
    items = _latest_per_item(items)
    assets: dict[str, dict] = {}
    stated: dict[str, tuple[bool | None, bool | None]] = {}
    taken: set[str] = set()
    #: folder name -> {(subfolder, file name): webUrl}, for add_frames.
    file_urls: dict[str, dict[tuple, str]] = {}

    for item in items:
        if "folder" not in item or item.get("deleted") or _relative_path(item):
            continue
        if (item.get("parentReference") or {}).get("path") is None:
            continue                                  # the drive root
        name = m.clean_text(item.get("name"))
        fields = ((item.get("listItem") or {}).get("fields") or {})
        demo_type = m.clean_text(_field(fields, "demo_type"))
        if not name:
            continue
        if demo_type not in m.TYPE_MAP or m.TYPE_MAP[demo_type] in m.FOLDER_ONLY_TYPES:
            result.skipped_no_demo_type += 1
            continue

        segment, all_segments = m.parse_segment(_field(fields, "segment"))
        hub_products = m.parse_lookup(_field(fields, "hub_products"))
        asset_id = (gxc_id(item["id"]) if library.gxc
                    else library.id_prefix + m.slugify(name, taken))
        asset = m.blank_asset(asset_id, name, m.TYPE_MAP[demo_type])
        asset.update(
            description=m.clean_text(_field(fields, "description")),
            products=hub_products,
            language=m.parse_language(_field(fields, "language")),
            segment=segment,
            segments=all_segments,
            content_depth=video_type(m.clean_text(_field(fields, "video_type"))),
            named_customer=m.clean_text(_field(fields, "named_customer")),
            video_subtype=m.clean_text(_field(fields, "video_subtype")),
            brightcove_id=m.clean_text(_field(fields, "brightcove_id")),
            # The video's own publish date, so a migrated back catalogue does
            # not all read as uploaded on migration day (HLR-A8).
            uploaded_at=(m.as_date(_field(fields, "original_publish_date"))
                         or m.as_date(item.get("createdDateTime"))
                         or m.as_date(item.get("lastModifiedDateTime"))),
            date_stated=bool(m.as_date(_field(fields, "original_publish_date"))),
            web_url=item.get("webUrl"),
            source_item_id=item.get("id"),
            search_text=_search_text(fields, hub_products),
            long_description=m.clean_text(_field(fields, "long_description")),
            submitted_by=(m.clean_text(_field(fields, "submitted_by")) or "").lower() or None,
            demo_owner=(m.clean_text(_field(fields, "demo_owner")) or "").lower() or None,
            demo_owner_name=m.clean_text(_field(fields, "demo_owner_name")),
            product_version=m.clean_text(_field(fields, "product_version")),
            consensus_uuid=(m.clean_text(_field(fields, "consensus_uuid")) or "").lower() or None,
        )
        stated[name] = (m.as_bool(_field(fields, "customer_facing")),
                        m.as_bool(_field(fields, "has_audio")),
                        bool(_field(fields, "language")))
        if item.get("hub_archived"):
            asset["sharepoint_archived"] = True     # in _Archive (sync.lift_archive)
        assets[name] = asset

    for item in items:
        if "file" not in item or item.get("deleted"):
            continue
        relative = _relative_path(item)
        if not relative:
            continue
        folder, _, subfolder = relative.partition("/")
        owner = assets.get(folder)
        if owner is None:
            result.orphan_files += 1
            continue
        resource = m.build_resource(m.clean_text(item.get("name")) or "", subfolder, item)
        owner["resources"].append(resource)
        result.resources += 1
        if resource["kind"] == "video" and item.get("webUrl"):
            file_urls.setdefault(folder, {})[
                (resource["subfolder"], resource["name"])] = item["webUrl"]

    for name, asset in assets.items():
        m.derive_video_facts(asset)
        m.apply_chosen_thumbnail(asset)
        main = next((r for r in asset["resources"]
                     if r["kind"] == "video" and r["name"] == asset.get("main_video")), None)
        url = main and file_urls.get(name, {}).get((main["subfolder"], main["name"]))
        if url:
            result.frame_urls[asset["id"]] = url
        # The columns are what the sheet said, so they beat the filename rule.
        m.apply_stated_flags(asset, *stated.get(name, (None, None, False))[:2])
        m.mark_assumed(asset, *stated.get(name, (None, None, False)))

    result.assets = len(assets)
    return [Asset.model_validate(a) for a in assets.values()], result


def add_posters(assets: list[Asset], result: VideoSyncResult, brightcove) -> None:
    """Each video's Brightcove poster as its thumbnail (Liwei, 2026-10-01).

    Every migrated video carries its BrightcoveID (155 of 155 on 2026-10-01)
    and none had a thumbnail, so their cards showed the placeholder cube. The
    address is stored, not the image: it is Brightcove's public CDN, and the
    card already falls back to its cover if an image ever fails to load.

    Read-only, and it fails alone: a Brightcove problem leaves the videos
    without posters and says so in the report; the library sync stands.
    """
    if brightcove is None:
        return
    wanted = [a.brightcove_id for a in assets if a.brightcove_id and not a.thumbnail_url]
    try:
        found = brightcove.cover_images(wanted)
    except Exception as exc:                                   # noqa: BLE001
        log.warning("brightcove posters failed: %s", exc)
        result.errors.append(f"posters: {str(exc)[:200]}")
        result.posters = 0
        return
    result.posters = 0
    for asset in assets:
        src = found.get(str(asset.brightcove_id or ""))
        if src and not asset.thumbnail_url:
            asset.thumbnail_url = src
            result.posters += 1


def add_frames(assets: list[Asset], result: VideoSyncResult) -> None:
    """A video with no other picture shows its main video's own picture,
    the one SharePoint makes from the video (Liwei, 2026-11-29).

    Videos uploaded through the Hub have no Brightcove poster, so their cards
    showed the generated cover: 34 of 34 AI Portfolio clips on staging,
    2026-11-29. SharePoint makes a still for every video it stores (800x450
    for all 34, read 2026-11-29), and the Hub already fetches, shrinks and
    caches SharePoint pictures through Graph (services/thumbnails.py): so
    the video file's own address is the thumbnail, and nothing is written to
    SharePoint or kept beside the video.

    Last in line: a picture someone chose (HubThumbnail), then the
    Brightcove poster, then this, then the generated cover. SharePoint makes
    the still a while after an upload; until it has one the card shows the
    cover, and thumbnails.get asks again after MISS_HOURS. SharePoint picks
    the frame; a picture chosen on the Details card replaces it.
    """
    for asset in assets:
        url = result.frame_urls.get(asset.id)
        if url and not asset.thumbnail_url:
            asset.thumbnail_url = url
            result.frames += 1


def sync_videos(client: GraphClient, repo, site: SiteRef | None = None,
                library: str | None = None, brightcove=None,
                which: VideoLibrary = DEMO_VIDEO) -> VideoSyncResult:
    """Read the whole library and replace this source's mirror.

    `which`: Demo Video or GXC Video; `library` overrides its name.
    `brightcove`: the client posters are read with; by default the one the
    settings describe, if any."""
    from backend.integrations.brightcove import get_brightcove_client

    library = library if library is not None else which.name
    site = site or client.resolve_site()
    drive = client.find_drive(site.site_id, library)
    if drive is None:
        raise ValueError(f"no library named {library!r} on {site.web_url}")

    read_at = utcnow().isoformat(timespec="seconds")      # D16, as in sync.py
    page = client.delta(drive.drive_id)
    # Ticked PreviewVideo files lead, as in the Demo Catalog (sync.py).
    from backend.integrations.graph.sync import mark_flags
    items, _, _ = mark_flags(client, site.site_id, drive.drive_id, page.items)
    from backend.integrations.graph.sync import lift_archive
    items, archive_id = lift_archive(items)
    assets, result = build_assets(_with_fields(client, drive, items, archive_id), which)
    result.library = library
    add_posters(assets, result,
                brightcove if brightcove is not None else get_brightcove_client())
    add_frames(assets, result)

    counter = getattr(repo, "count_source_rows", None)
    previous = counter(which.source) if counter else 0
    repo.replace_source_rows(assets, source_system=which.source,
                             allow_shrink=previous < SHRINK_GUARD_FROM)
    # Once the mirror holds them: an id that changed for the same folder takes
    # the Hub's own data with it (json_repo.adopt_new_ids). GXC: the ids made
    # from titles before B10. Demo Video: a folder renamed, by a migration
    # sheet's new title or by hand, has a new id (2026-11-12).
    if adopt := getattr(repo, "adopt_new_ids", None):
        adopt(assets, which.source)
    if stamp := getattr(repo, "record_sync", None):
        stamp(which.source)
    if stamp_read := getattr(repo, "record_read", None):
        stamp_read(which.source, read_at)
    log.info("%s sync: %d video(s) from %r, %s poster(s), %d video picture(s)",
             which.source, result.assets, library, result.posters, result.frames)
    return result
