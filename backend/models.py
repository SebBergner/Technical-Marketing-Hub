"""Pydantic models — the shape of data at the application's edges.

These describe what the REST API returns and what the integrations must produce.
Storage is separate: `json_repo.py` keeps the mirror/owned split on disk,
while these describe the single joined view the frontend consumes.
"""
from __future__ import annotations

from datetime import date, datetime
from enum import Enum
from typing import Generic, TypeVar

from pydantic import (BaseModel, ConfigDict, Field, computed_field, field_validator,
                      model_validator)

T = TypeVar("T")


# ------------------------------------------------------------------ taxonomy
class AssetType(str, Enum):
    VIDEO = "video"
    LDK = "ldk"          # Live Demo Kit
    VDK = "vdk"          # Video Demo Kit  (expansion still to be confirmed)
    VM = "vm"            # Virtual Machine
    WIKI = "wiki"        # present in the mockup, absent from the requirements doc
    #: A standalone CAD dataset folder (ContentType "CAD Model" in the Demo
    #: Catalog library) -- not a demo, has no Demo Type. 280 of these measured
    #: 2026-09-09, previously excluded from the catalogue entirely.
    CAD_MODEL = "cad_model"
    #: A presenter's companion to a demo: recordings, a talk track, clips and
    #: a link that launches the app. PTC staff only, behind an Admin switch
    #: while new (services/enablement_kits.py, 2026-12-18).
    ENABLEMENT_KIT = "enablement_kit"


class FunnelStage(str, Enum):
    AWARENESS = "Awareness"
    CONSIDERATION = "Consideration"
    DECISION = "Decision"
    POST_SALE = "Post-Sale"


class ContentDepth(str, Enum):
    """Same vocabulary the Request-New-Asset form recommends, so what gets
    requested and what gets tagged are one taxonomy."""
    TEASER = "Teaser"
    OVERVIEW = "Overview"
    EXPLAINER = "Explainer"
    WALKTHROUGH = "Walkthrough"


class VideoType(str, Enum):
    """An asset's Video Type (stored as `content_depth`), five values.

    Liwei, 2026-09-29: the Hub uses the "Demo Video" library's five, and the
    Hub's older three map onto them (LEGACY_VIDEO_TYPES). The Request form
    keeps its own four (`ContentDepth`), because those are recommendations
    written to the SharePoint request list, not tags on an asset.
    """
    TECHNICAL_OVERVIEW = "Technical Overview"
    TECHNICAL_WALKTHROUGH = "Technical Walkthrough"
    TECHNICAL_TEASER = "Technical Teaser"
    #: Experience assets (2026-10-27): attract loops, presenter support, XDP clips.
    EXPERIENCE_ASSET = "Experience Asset"
    #: Retired as a type 2026-10-27 -- it is an Experience Asset's subtype now;
    #: kept so anything still carrying it reads.
    PRESENTER_SUPPORT = "Presenter Support"
    OTHER = "Other"


#: The older three, still in mirrors written before the switch and in links
#: and Request-form lookups that say `depth=Overview`.
LEGACY_VIDEO_TYPES = {
    "Overview": VideoType.TECHNICAL_OVERVIEW.value,
    "Walkthrough": VideoType.TECHNICAL_WALKTHROUGH.value,
    "Teaser": VideoType.TECHNICAL_TEASER.value,
}


def video_type(value) -> str | None:
    """Any spelling we have stored or been sent, as one of the five, or None."""
    if value is None:
        return None
    text = str(getattr(value, "value", value)).strip()
    text = LEGACY_VIDEO_TYPES.get(text, text)
    return text if text in {v.value for v in VideoType} else None


def video_type_filter(values: list[str]) -> list[str]:
    """A `depth=` filter as given, with the older three spelled the new way.

    Unknown values are kept, so they match nothing -- dropping them would turn
    "Explainer" (a Request-form value no asset carries) into no filter at all.
    """
    return [LEGACY_VIDEO_TYPES.get(v, v) for v in values]


class ResourceKind(str, Enum):
    """What a file inside an asset folder is.

    Derived from the extension. The Demo Catalog holds ~3,400 files ending
    `.1` `.2` `.3` — Creo's versioned CAD format (`part.prt.1`), which is why
    a plain extension lookup is not enough.
    """
    VIDEO = "video"
    DOCUMENT = "document"      # docx, pptx, pdf
    DATASET = "dataset"        # zip, rar, 7z
    CAD = "cad"                # .creo, .xpr, .prt.N, .asm.N, .drw.N
    IMAGE = "image"
    OTHER = "other"


class Audience(str, Enum):
    """Who a resource may be shown to.

    PTC's own file naming carries this: 54% of the 1,219 catalogue videos are
    marked `Customer Facing`/`CF` or `Internal Only`/`Training`. It is a
    property of the individual file, not of the asset — one demo kit routinely
    ships both cuts.
    """
    CUSTOMER_FACING = "customer_facing"
    INTERNAL = "internal"
    UNKNOWN = "unknown"


class LifecyclePhase(str, Enum):
    PLAN = "PLAN"
    DEFINE = "DEFINE"
    DESIGN = "DESIGN"
    IMPROVE = "IMPROVE"
    VALIDATE = "VALIDATE"


# ------------------------------------------------------------------ sub-models
class Capability(BaseModel):
    phase: LifecyclePhase
    title: str
    chips: list[str] = Field(default_factory=list)
    narration: str | None = None


class ValueRoadmap(BaseModel):
    """AI-derived. Never hand-entered, and null until the asset is indexed —
    the UI shows an honest 'not indexed yet' state rather than inventing one."""
    description: str | None = None
    value_drivers: list[str] = Field(default_factory=list)
    capabilities: list[Capability] = Field(default_factory=list)
    indexed_at: datetime | None = None
    model: str | None = None


class IndexTag(BaseModel):
    """A process or capability from the Value Roadmap taxonomy. Capability ids
    are `<process id>--<capability id>`, AMP's own spelling."""
    type: str = "capability"
    id: str
    name: str
    process_id: str | None = None


class IndexScene(BaseModel):
    """A stretch of a video, in seconds, with what it shows."""
    start_s: float
    end_s: float | None = None
    description: str | None = None
    tags: list[IndexTag] = Field(default_factory=list)


class IndexTerm(BaseModel):
    """A business initiative, challenge or metric, with the evidence the
    analysis quoted from the video."""
    term: str
    evidence: str | None = None


class VideoIndex(BaseModel):
    """One video's index, as its `<video>.index.json` holds it
    (services/value_index.py; AMP's format)."""
    video: str | None = None            # the file it describes; None if none matched
    video_item_id: str | None = None
    subfolder: str | None = None
    file: str | None = None             # the index file's own name
    description: str | None = None
    primary_area: str | None = None
    products: list[str] = Field(default_factory=list)
    confidence: str | None = None
    processes: list[IndexTag] = Field(default_factory=list)
    capabilities: list[IndexTag] = Field(default_factory=list)
    scenes: list[IndexScene] = Field(default_factory=list)
    summary: str | None = None
    value_drivers: list[str] = Field(default_factory=list)
    initiatives: list[IndexTerm] = Field(default_factory=list)
    challenges: list[IndexTerm] = Field(default_factory=list)
    metrics: list[IndexTerm] = Field(default_factory=list)
    used_audio: bool | None = None
    used_visuals: bool | None = None
    source: str | None = None
    generated_at: str | None = None
    model: str | None = None


class ValueIndex(BaseModel):
    """A demo's Value Roadmap index: each indexed video, and the names the
    filters use. AI output, shown only with "Preview the Value Roadmap"."""
    videos: list[VideoIndex] = Field(default_factory=list)
    processes: list[str] = Field(default_factory=list)
    capabilities: list[str] = Field(default_factory=list)
    value_drivers: list[str] = Field(default_factory=list)


class AssetResource(BaseModel):
    """One file inside an asset folder."""
    name: str
    kind: ResourceKind
    audience: Audience = Audience.UNKNOWN
    subfolder: str | None = None       # path below the asset folder, None = root
    extension: str | None = None
    has_audio: bool | None = None      # only when the filename says so

    #: Straight off the driveItem, both of them free: Graph returns `size` and
    #: a `video` facet in the same children listing the sync already makes, so
    #: this costs no extra request. Seb said in the review that duration,
    #: resolution and frame rate were in the file metadata; they are.
    size_bytes: int | None = None
    duration_seconds: int | None = None
    width: int | None = None
    height: int | None = None

    #: This file's own Graph item id, also free from the same children
    #: listing. It is what a download link resolves at click time -- never
    #: stored as a URL itself, because Graph's pre-authenticated download URL
    #: expires in about an hour and a mirror can sit for weeks. None on
    #: resources synced before this field existed, or on a Consensus asset,
    #: which has no folder to point into; either way the file name renders as
    #: plain text instead of a dead link.
    item_id: str | None = None

    #: Also free from the same driveItem, for the Properties table the
    #: preview modal shows (Seb's AMP screenshots, 2026-09-08, had exactly
    #: these). Both who-fields, not just modified_by: AMP's own panel shows
    #: "Created by" and separately implies "Last modified" -- one person can
    #: differ from the other, and the table now has room for both.
    created_at: str | None = None
    created_by: str | None = None
    modified_at: str | None = None
    modified_by: str | None = None

    #: Ticked PreviewVideo in SharePoint: the video the demo is previewed
    #: with. Changed on the Details card (A1, 2026-10-26).
    preview: bool = False
    #: Ticked HubThumbnail: the picture the demo's card shows (B5,
    #: 2026-10-26). Not listed among the demo's files.
    hub_thumbnail: bool = False


class AssetStats(BaseModel):
    views: int = 0
    downloads: int = 0
    launches: int = 0
    shares: int = 0


# ------------------------------------------------------------------ asset
# ─────────────────────────────────────────────────────────── virtual machines
class VmBlock(BaseModel):
    """One paragraph, list item or table of a VM page section.

    `sealed` marks a block whose content was a credential. Its text is not
    here -- only a placeholder travels with the public record, and the content
    itself lives in a separate file read by one signed-in endpoint
    (backend/integrations/graph/vm_pages.py explains why).
    """
    kind: str                                  # "p" | "li" | "table"
    text: str | None = None
    rows: list[list[str]] | None = None
    #: Links written inside this block, kept so "Download from FTP" stays a
    #: link. Rendered beside the text, never as HTML.
    links: list["VmLink"] = Field(default_factory=list)
    sealed: bool = False


class VmSection(BaseModel):
    """A heading of the source page and everything under it."""
    id: str                                    # anchor, unique within the page
    heading: str | None = None                 # None: the text before any heading
    blocks: list[VmBlock] = Field(default_factory=list)
    #: The whole section is credentials (e.g. "Admin Credentials"), so even
    #: its structure is withheld until someone signs in.
    sealed: bool = False


class VmLink(BaseModel):
    label: str
    url: str
    kind: str                                  # cloud_portal | download | vm_page | other


class VmDocument(BaseModel):
    """A file the page embeds or links to -- release notes, guides.

    `asset_id` + `item_id` are set when the file is one the catalogue already
    mirrors (most live in Demo Catalog/Release Notes), which lets the Hub's
    existing preview and download work on it. Otherwise it opens in SharePoint.
    """
    name: str
    url: str
    asset_id: str | None = None
    item_id: str | None = None


class VmRelated(BaseModel):
    """An asset connected to this VM, and how we know.

    `via` is shown to the reader, because a link someone wrote on the page
    and a match we worked out from the title deserve different trust.
      page      linked from the VM page itself
      supports  named in the page's "Supported Demo Material" query
      inferred  same product family and dataset -- a suggestion, labelled so
    """
    asset_id: str
    title: str
    type: AssetType
    via: str


class VmSupportsFilter(BaseModel):
    """"Every PLM LDK runs here" -- a whole slice of the catalogue.

    From queries like `Segment:"PLM" AND WORDS(LDK)`. Rendered as a filter
    link with a count rather than expanded into a list of hundreds.
    """
    label: str
    segment: str | None = None
    type: AssetType | None = None


class VmVersion(BaseModel):
    """Another version of the same VM, for moving between them."""
    asset_id: str
    title: str
    version: str | None = None


class VmDetail(BaseModel):
    """Everything a VM page says beyond the common asset fields."""
    version: str | None = None
    #: Which VM this is a version of -- the title up to its first version
    #: number, normalised ("windchill", "alm cb"). None when the title has no
    #: version, which makes the VM a line of its own.
    line: str | None = None
    #: The newest version of the same line, when this is not it. Listings
    #: leave a superseded VM out (backend/services/listing.py).
    superseded_by: str | None = None
    #: Every other version of the line, newest first.
    other_versions: list[VmVersion] = Field(default_factory=list)
    page_modified_by: str | None = None
    ptc_only: bool = False
    sections: list[VmSection] = Field(default_factory=list)
    actions: list[VmLink] = Field(default_factory=list)
    documents: list[VmDocument] = Field(default_factory=list)
    related_vms: list[VmRelated] = Field(default_factory=list)
    related_demos: list[VmRelated] = Field(default_factory=list)
    supports: list[VmSupportsFilter] = Field(default_factory=list)
    #: How many sealed blocks and sections there are, so a reader who is not
    #: signed in is told there is something to sign in for.
    sealed_count: int = 0
    #: Public section text, flattened for search. Never contains sealed text.
    search_text: str = ""


VmBlock.model_rebuild()


class UsedByVm(BaseModel):
    """On a demo's detail: a VM that says it runs this demo."""
    asset_id: str
    title: str
    via: str


class KitLink(BaseModel):
    """On a detail page: an Enablement Kit and the demo it is for, either way
    round (services/enablement_kits.py)."""
    asset_id: str
    title: str
    type: str | None = None
    #: On a demo's page, a kit's launch button words; None when it has no link.
    launch_label: str | None = None


class AssetBase(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str                                   # stable slug — never changes, never reused
    type: AssetType
    #: Which platform this came from: "sharepoint", "consensus", "seed".
    #: The Portal is a federated index, so the UI labels every result with its
    #: origin — a demo kit to run and a recorded video to send are different
    #: things, and a reader must be able to tell them apart at a glance.
    source: str = "sharepoint"
    title: str
    description: str | None = None

    products: list[str] = Field(default_factory=list)
    #: The families those products roll up to, derived by
    #: backend.services.taxonomy. On the summary because the UI needs it per
    #: card -- colouring a cover, grouping a grid -- and a client that
    #: re-derives it from the product strings gets it wrong: "KEPServerEX" is
    #: Kepware and says so nowhere in its name. One rule, in one place.
    #:
    #: These are DERIVED families, nineteen of them, and they are what the
    #: secondary product filter narrows by.
    product_families: list[str] = Field(default_factory=list)
    #: The umbrella families the team browses by -- eight, decided rather than
    #: derived (taxonomy.PRODUCT_FAMILIES). Empty is a real answer: 200 assets
    #: sit in no umbrella and are still searchable, which is the whole reason
    #: the two lists are separate.
    umbrella_families: list[str] = Field(default_factory=list)
    funnel_stage: FunnelStage | None = None
    #: The Video Type. Named for its history; see VideoType.
    content_depth: VideoType | None = None
    language: str = "en"
    segment: str | None = None                # CAD / PLM / IPL
    #: Every segment the demo is under, in SharePoint's order (2026-12-18): the
    #: Segment column is a multi-choice, and an XDP kit ticks ALM, CAD, PLM and
    #: SLM. `segment` is the first of them, for what needs exactly one: whose
    #: owners a feedback report goes to, and sorting by segment.
    segments: list[str] = Field(default_factory=list)
    industry: str | None = None
    value_drivers: list[str] = Field(default_factory=list)
    #: Free-form labels from the source platform, stored verbatim.
    #:
    #: Consensus maintains these by hand and a single demo's tags routinely
    #: span four of our dimensions at once — "PLM, Teaser, Prospecting,
    #: Windchill" is segment, depth, funnel stage and product. They are kept
    #: raw as well as classified, because the classifier only recognises
    #: vocabularies we have verified, and dropping the rest would throw away
    #: the signal a person deliberately added.
    tags: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _segment_is_the_first(self):
        """`segment` and `segments` say the same thing: a record that has only
        one of them (written before 2026-12-18, or by a source with a single
        segment) gets the other."""
        if self.segment is None and self.segments:
            self.segment = self.segments[0]
        if not self.segments or self.segments[0] != self.segment:
            # `segment` decides, as in json_repo._segments.
            self.segments = [self.segment] if self.segment else []
        return self

    @field_validator("content_depth", mode="before")
    @classmethod
    def _one_of_the_five(cls, value):
        """Older spellings become the five; anything unknown is dropped
        rather than failing the whole record."""
        return video_type(value)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def extra_tags(self) -> list[str]:
        """`tags`, minus everything another field of this asset already says.

        Derived rather than stored, and deliberately: it is a pure function of
        `tags` and the classifier, so storing it would add a copy that goes
        stale the moment a tag vocabulary changes — and would need a re-sync
        to fix, for a value that costs nothing to compute. See
        taxonomy.unclassified_tags() for what survives and why.
        """
        from backend.services import taxonomy      # local: avoids a cycle
        return taxonomy.unclassified_tags(self.tags)

    customer_facing: bool = True
    has_narrated_audio: bool | None = None    # gates external sharing for video
    named_customer: str | None = None

    #: thumbnail_url is a picture someone chose on the Details card
    #: (HubThumbnail, B5): no other picture replaces it.
    thumbnail_chosen: bool = False
    uploaded_at: date | None = None
    #: `uploaded_at` is a date someone stated -- the Original publish date
    #: column, the source platform's own date (Consensus), or the date given
    #: on a Hub upload -- rather than one read off the files (Serge,
    #: 2026-10-23: show the publication date, not a copy or import date).
    #: The tile says "Published" for one and "Updated" for the other.
    date_stated: bool = False
    duration_seconds: int | None = None
    thumbnail_url: str | None = None
    #: Where to open this on its own platform. On list responses because a grid
    #: card links out; a Consensus result is useless without it.
    web_url: str | None = None
    #: The demo's page under SitePages/Demo Catalog, when it has one
    #: (backend/integrations/graph/demo_pages.py). For a page-only demo it is
    #: also `web_url`.
    page_url: str | None = None
    #: The partner group may not download from this demo's folder in
    #: SharePoint (partner_access.py); partners get its files' names only.
    partner_restricted: bool = False
    #: Internal (2026-10-07): only "Access internal content" opens its files.
    #: `internal_source` says why -- "sharepoint" (the folder is closed to
    #: partners there) or "hub" (marked on the Hub).
    internal: bool = False
    internal_source: str | None = None
    #: From the GXC Video library (2026-10-29): listed only for "Access GXC
    #: videos", and downloaded only while Admin allows it.
    gxc: bool = False
    #: A GXC video (B10): the viewer's own personal link token, set on the
    #: response -- for the address bar, Share Internally and card links.
    share_token: str | None = None
    #: A GXC video for the GXC group alone (backend/gxc_shares.py): no
    #: personal link, no Share Internally. Set on the response.
    gxc_group_only: bool = False
    #: How old, in the bands people see (services/content_age.py): new,
    #: recent, aging, older -- None without a date.
    age_band: str | None = None
    #: A reviewer confirmed the interface shown still matches today's release
    #: (Serge's "Still current", 2026-10-13). Until this date; replaces the
    #: age badge while it lasts.
    still_current_until: date | None = None
    still_current_by: str | None = None
    #: Retired in the Hub (2026-10-14): out of every list and search, still in
    #: SharePoint and Consensus. Different from Internal, which limits who
    #: opens the files of a demo everyone can still find.
    archived: bool = False
    archived_at: str | None = None
    #: Uploaded through the Hub and not yet published (2026-10-15):
    #: "pending" (waiting for review) or "sent_back". Out of every list until
    #: a reviewer publishes it; its uploader and reviewers can open it by id.
    upload_review: str | None = None
    #: Who made it: the SharePoint file creator of its main video, or of most
    #: of its files (sharepoint_mapping.content_creator, 2026-10-14). As
    #: SharePoint writes it, "Last, First".
    creator: str | None = None
    #: Who submitted it, for a demo made through the Hub: the submitted_by
    #: column (upload_targets.SUBMITTED_COLUMN, 2026-10-21), an email address.
    #: Credited as the creator ahead of the files' creator.
    submitted_by: str | None = None
    #: Who to ask about the demo (A4, Liwei 2026-10-23): the DemoOwner text
    #: column, an email address. Filled with the uploader on upload, edited
    #: on the Details card; empty on demos that came in bulk. Credited as the
    #: creator ahead of everything else.
    demo_owner: str | None = None
    #: The owner's name as it should show: the DemoOwnerName column
    #: (2026-11-05). `creator` already carries it; kept for the editor.
    demo_owner_name: str | None = None
    #: The Product Version column (A11, 2026-10-26), as typed; "N/A" when the
    #: uploader said it does not apply, which the page does not show.
    product_version: str | None = None

    # cross-references — the four ID spaces the Portal exists to correlate
    source_item_id: str | None = None         # SharePoint list item
    brightcove_id: str | None = None          # where the stream comes from
    consensus_uuid: str | None = None         # how it goes out externally
    #: A SharePoint video linked to a Consensus demo by its ConsensusUUID
    #: (services/consensus_link.py, 2026-11-29): that demo's id, title and
    #: Consensus page. The demo itself is then out of the catalogue.
    consensus_demo: dict | None = None
    #: Every Consensus demo this video stands for (2026-12-01): the chapter
    #: or demo it links, and the same video uploaded again on its own. Each
    #: {"id", "uuid", "title", "url", "kind", "position", "of", "how", "hidden",
    #: "created_at"}; newest first. `consensus_demo` is the first of them.
    consensus_demos: list[dict] = Field(default_factory=list)
    #: A Consensus demo partly on SharePoint (2026-12-01): {"linked", "total",
    #: "chapters": [{"position", "name", "seconds", "asset_id", "asset_title"}]}.
    sharepoint_progress: dict | None = None
    #: A Consensus demo's own facts from V1's reports call (2026-12-01):
    #: "single", "standard" (a playlist), "advanced" or "flow"; when it was
    #: created; and its videos in order, [{"uuid", "name", "seconds",
    #: "position"}] -- None for advanced and flow, which list none.
    consensus_kind: str | None = None
    consensus_created_at: str | None = None
    consensus_videos: list[dict] | None = None
    #: An Advanced Video Demo (services/collections.py, 2026-11-29):
    #: {"count": videos shown, "label"}; None for every other demo.
    collection: dict | None = None
    #: The Advanced Video Demos this video is in: [{"id", "title"}].
    in_collections: list[dict] = Field(default_factory=list)
    #: What the demo is called inside Consensus, which is not `title`.
    #:
    #: `title` is the friendly display name and it is NOT unique -- three
    #: separate demos are called "Benefits of Mathcad Prime". `internalTitle`
    #: is the pipe-delimited convention the Consensus library lists and
    #: searches by ("Role-Based Demonstration | Mathcad Prime | Capabilities
    #: Playlist | Select a Role"), so a search built from `title` can miss the
    #: demo entirely.
    internal_title: str | None = None

    stats: AssetStats = Field(default_factory=AssetStats)
    #: Views recorded by the SOURCE platform, not by us.
    #:
    #: Kept apart from `stats.views` on purpose. `stats` is Portal-owned — our
    #: own counters, which a sync must never overwrite — while this arrives
    #: with the record and is replaced wholesale like any other mirrored field.
    #: Writing Consensus's `usage` into stats.views silently discarded it,
    #: because Portal-owned data is not part of the mirror.
    external_views: int | None = None

    #: Whether a Value Roadmap exists, without shipping the whole thing in list
    #: responses. Lets the UI show an honest "not indexed yet" state in a grid.
    has_roadmap: bool = False

    #: Resource counts, cheap enough for list responses. The resources
    #: themselves only travel on the detail endpoint.
    resource_count: int = 0
    video_count: int = 0
    #: Whether the Hub knows which video to play first (main_video on the
    #: detail): the one ticked PreviewVideo, or the name rules' pick.
    has_main_video: bool = False
    #: Complete count per ResourceKind, including kinds not listed individually.
    resource_counts: dict[str, int] = Field(default_factory=dict)

    @property
    def can_share_externally(self) -> bool:
        """Consensus can only send content already registered there. Without a
        UUID the share is impossible, and the UI must say so rather than fake it."""
        return bool(self.consensus_uuid) and self.customer_facing


class AssetSummary(AssetBase):
    """What list endpoints return — no Value Roadmap, which is large."""


class RelatedDemo(AssetSummary):
    """One of a demo's related demos (A13). `picked`: chosen by someone with
    Edit metadata rather than found by the scorer -- shown first, unmarked."""
    picked: bool = False


class Asset(AssetBase):
    """Full detail, including the derived index."""
    value_roadmap: ValueRoadmap | None = None
    #: From the demo folder's `*.index.json` files (2026-11-24); None until
    #: one exists, and for anyone without "Preview the Value Roadmap".
    value_index: ValueIndex | None = None
    rails: list[str] = Field(default_factory=list)
    is_editor_pick: bool = False

    #: Every file but CAD. CAD is excluded — 42% of the
    #: catalogue's files are Creo version files (`part.prt.1`) that nobody picks
    #: from a list; `resource_counts` still reports them.
    resources: list[AssetResource] = Field(default_factory=list)
    #: Filename of the video that represents this asset.
    #:
    #: Resolved automatically when the folder holds exactly one video, or
    #: exactly one marked Customer Facing — together that covers 281 of the 396
    #: assets that have any video. The remaining 122 need a human to choose, so
    #: this stays None rather than guessing.
    main_video: str | None = None
    #: VM pages only (type == vm).
    vm: VmDetail | None = None
    #: Demo Video assets: the sheet's Long Description (the short one is
    #: `description`). Detail page only, shown at the end of the Details
    #: section (Liwei, 2026-09-30).
    long_description: str | None = None
    #: Words a search should find that no displayed field carries: for a
    #: Demo Video asset, the long description, products outside the Hub's
    #: list (ThingWorx, Vuforia...), the gallery and its section (Liwei,
    #: 2026-09-29: "不进入 product，能被搜索"). Stored in the mirror and read by
    #: the search; always null on API responses (json_repo._common skips it).
    search_text: str | None = None
    #: Demo pages only, mirror only: the Demo Catalog folder the page points
    #: at, which json_repo matches to that folder's demo, and when the page
    #: last changed (so an unchanged page's web parts are not re-read).
    page_folder: str | None = None
    page_modified: str | None = None
    #: The page's own story (demo_pages.overview_of, 2026-10-21): {"intro":
    #: [{kind, text}], "sections": [{title, text, files}]}, carried to the
    #: demo of the folder it describes; the demo page draws it.
    overview: dict | None = None
    #: Values the Hub inferred rather than read from a filled column
    #: (sharepoint_mapping.mark_assumed): customer_facing, has_narrated_audio,
    #: language. Shown as "assumed" -- to people who may edit metadata only
    #: (Liwei, 2026-10-28: not to visitors or partners); the date has
    #: date_stated for the same.
    assumed: list[str] = Field(default_factory=list)
    #: A Consensus demo: the fields set on the Hub (services/
    #: consensus_overrides.py, 2026-11-18), and what Consensus itself says
    #: for each overridable field. Empty / None for every other demo.
    hub_set: list[str] = Field(default_factory=list)
    consensus_values: dict | None = None
    #: The demo's folder sits in its library's _Archive folder (A8, 2026-10-28).
    sharepoint_archived: bool = False
    #: A Demo Video's Video Subtype column, as written (Content to review
    #: asks for a Named customer on a Customer video, 2026-10-28).
    video_subtype: str | None = None
    #: Set on the response for a partner on a partner-restricted demo: the
    #: files are listed without the ids that open or download them.
    files_locked: bool = False
    #: Set on the response for a GXC video while Admin keeps its downloads
    #: off: previews play, Download is refused.
    downloads_off: bool = False
    #: A GXC video opened through a personal link by someone outside the GXC
    #: group: no Open in SharePoint, which would not open for them.
    gxc_link_only: bool = False
    #: Every other asset: the VMs whose pages say they run it.
    used_by_vms: list[UsedByVm] = Field(default_factory=list)
    #: An Enablement Kit: the words of its launch button (None: no link), and
    #: the link itself for whoever may edit it -- everyone else launches
    #: through /api/assets/{id}/launch and never sees the address.
    launch_label: str | None = None
    launch_url: str | None = None
    #: An Enablement Kit: the demos it is the enablement for.
    for_demos: list[KitLink] = Field(default_factory=list)
    #: A demo: the Enablement Kits for it, for whoever may see them.
    enablement_kits: list[KitLink] = Field(default_factory=list)


class AdvancedSearchHit(BaseModel):
    """One row of Advanced Search: a demo, and which of its files matched.

    Advanced Search (Liwei, 2026-09-30) also looks inside the folder -- every
    listed file's name -- so a query can find the demo that HOLDS
    "Bobcat_03_Engineering.mp4" even when neither its title nor its
    description says "engineering". `files` is only the files whose names
    match; the whole list stays on the detail page.
    """
    asset: AssetSummary
    #: Which of the demo's own fields hold every term: "title", "details"
    #: (description, tags, products...). Empty when only file names matched.
    matched_in: list[str] = Field(default_factory=list)
    files: list[AssetResource] = Field(default_factory=list)


# ------------------------------------------------------- metadata proposals
class ProposalState(str, Enum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    #: Confirmed by a human AND written back to SharePoint. Only reachable once
    #: Graph write access exists.
    WRITTEN = "written"


class ProposalOrigin(str, Enum):
    CONSENSUS = "consensus"
    BRIGHTCOVE = "brightcove"
    FILENAME = "filename"
    MANUAL = "manual"


class MetadataProposal(BaseModel):
    """A suggested value for one field of one asset, awaiting confirmation.

    Never applied automatically. Matching against the live Consensus tenant
    produced confident-looking false positives before the matcher was
    tightened, and the same class of error will recur — so a human decides,
    and the confidence exists to let them triage lowest-first.
    """
    model_config = ConfigDict(from_attributes=True)

    asset_id: str
    asset_title: str | None = None
    field: str
    proposed_value: str | None = None
    #: What the asset currently holds, so a reviewer sees the actual change.
    current_value: str | None = None
    confidence: float | None = None
    origin: ProposalOrigin
    state: ProposalState = ProposalState.PENDING
    #: Human-readable justification, e.g. the matched Consensus demo title.
    evidence: str | None = None
    decided_by: str | None = None
    decided_at: datetime | None = None
    #: When the accepted value reached SharePoint. Distinct from decided_at:
    #: acceptance and write-back are separate steps that can be days apart.
    written_at: datetime | None = None


class ProposalSummary(BaseModel):
    total: int = 0
    by_state: dict[str, int] = Field(default_factory=dict)
    by_field: dict[str, int] = Field(default_factory=dict)
    by_origin: dict[str, int] = Field(default_factory=dict)
    #: Accepted but not yet pushed to SharePoint — the Graph write backlog.
    pending_writeback: int = 0


# ------------------------------------------------------------------ facets
class FacetValue(BaseModel):
    value: str
    label: str | None = None
    count: int


class Facets(BaseModel):
    """Drives the sidebar counts and every filter dropdown, so neither is
    hardcoded in the markup any more."""
    types: list[FacetValue] = Field(default_factory=list)
    products: list[FacetValue] = Field(default_factory=list)
    funnel_stages: list[FacetValue] = Field(default_factory=list)
    segments: list[FacetValue] = Field(default_factory=list)
    industries: list[FacetValue] = Field(default_factory=list)
    value_drivers: list[FacetValue] = Field(default_factory=list)
    #: The Value Roadmap index's processes and capabilities (2026-11-24);
    #: empty for anyone without "Preview the Value Roadmap".
    processes: list[FacetValue] = Field(default_factory=list)
    capabilities: list[FacetValue] = Field(default_factory=list)
    languages: list[FacetValue] = Field(default_factory=list)
    content_depths: list[FacetValue] = Field(default_factory=list)
    #: Which platform results come from. Always present, so the UI can label
    #: and filter by origin without a second call.
    sources: list[FacetValue] = Field(default_factory=list)
    #: The one product filter that reaches BOTH platforms. SharePoint records
    #: the specific module ("Windchill PDMLink") and Consensus the brand
    #: ("Windchill"); only the family is common to both.
    product_families: list[FacetValue] = Field(default_factory=list)
    #: The eight umbrellas the navigation browses by, in the team's order,
    #: including any at zero. Drives Browse by Product.
    umbrella_families: list[FacetValue] = Field(default_factory=list)
    #: Each product family in `product_families` -> the umbrella it rolls
    #: into ("Mathcad" -> "Creo"), for those that have one. A link filtered
    #: by product (/?family=Mathcad) lights that umbrella in Browse by
    #: Product (Liwei, 2026-11-29); the mapping is taxonomy.py's, sent rather
    #: than copied into the page.
    family_umbrellas: dict[str, str] = Field(default_factory=dict)
    #: Consensus's hand-maintained labels. Kept as their own facet rather than
    #: folded into the others, because a tag can mean anything and pretending
    #: otherwise would put unrelated content behind a filter.
    tags: list[FacetValue] = Field(default_factory=list)
    #: Age bands (new, recent, aging, older) then years, newest first.
    published: list[FacetValue] = Field(default_factory=list)
    total: int = 0


# ------------------------------------------------------------------ paging
class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    limit: int
    offset: int
    #: Set when the search as typed found nothing and was tried again in
    #: other words ("creo13" -> "creo 13"; relevance.rescue, 2026-11-25).
    searched_as: str | None = None


# ------------------------------------------------------------------ requests
class RecommendedAsset(BaseModel):
    level: ContentDepth
    channels: list[str] = Field(default_factory=list)
    decision: str | None = None               # use-as-is | refresh | new


class RequestAssetType(str, Enum):
    """What a New Asset Inquiry asks for: the form's four choices. Apart
    from AssetType, which is what the catalogue holds -- "Other" is a
    request, never a kind of demo (Elio, 2026-11-09)."""
    VIDEO = "video"
    VDK = "vdk"
    LDK = "ldk"
    OTHER = "other"


class AssetRequestCreate(BaseModel):
    asset_type: RequestAssetType
    products: list[str] = Field(default_factory=list)
    brief: str | None = None
    narrative: str | None = None
    video_kind: str | None = None
    target_length: str | None = None
    #: none | footage | story — the form's own values, mapped to readable
    #: labels on the way into SharePoint.
    customer_involvement: str | None = None
    named_customer: str | None = None
    distribution_channels: list[str] = Field(default_factory=list)
    #: Derived from the channels by CHANNEL_TO_DEPTH, and carried so the team
    #: can see what the requester was told to expect.
    content_depth: ContentDepth | None = None
    recommendations: list[RecommendedAsset] = Field(default_factory=list)
    needed_by: date | None = None
    #: Why that date — "product launch, trade show, exec review". A deadline
    #: with a reason behind it can be negotiated; one without cannot.
    compelling_event: str | None = None
    starting_materials: list[str] = Field(default_factory=list)
    requester_name: str | None = None
    requester_email: str | None = None
    requester_team: str | None = None
    notes: str | None = None


class AssetRequest(AssetRequestCreate):
    model_config = ConfigDict(from_attributes=True)

    id: str
    submitted_at: datetime
    status: str = "new"
    #: The list item this became, once SharePoint has it. None means the local
    #: copy is the only one — see `synced`.
    sharepoint_item_id: str | None = None
    #: False when SharePoint could not be reached. The submission is safe
    #: either way; this is what says a retry is owed.
    synced: bool = False
