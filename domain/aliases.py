"""Register exhibit-label synonyms bound to one exact edition revision."""
from unicodedata import normalize

from runtime.errors import BusinessError

from domain import catalog
from domain.inputs import anonymous, code, integer, now, privacy

FIELDS = catalog.FIELDS


def label_key(text):
    """Normalize a term so full-width, case and padding differences do not split a label."""
    return normalize("NFKC", text).casefold().strip()


def appears(label_text, term):
    return label_key(term) in label_key(label_text)


def record(conn, body, _role):
    """Bind a colloquial term to wording actually printed on the current exhibit label."""
    privacy(body)
    work_key = code(body, "work")
    item = catalog.work(conn, work_key)
    revision = integer(body, "expected_revision", 1, 1_000_000)
    if item["revision"] != revision:
        # A revision committed first: the label wording this registration cites no longer exists.
        raise BusinessError("A newer exhibition description already replaced this label", code="edition_stale")
    section = body.get("section")
    if section is not None:
        if not isinstance(section, str) or section not in FIELDS:
            raise BusinessError("A synonym must reference an exhibit label section", 422, code="input")
        shown = catalog.edition(conn, work_key, revision)[section]
    else:
        shown = " ".join(catalog.edition(conn, work_key, revision)[field] for field in FIELDS)
    canonical = anonymous(body, "canonical", 1, 40)
    alias = anonymous(body, "alias", 1, 40)
    if label_key(canonical) == label_key(alias):
        raise BusinessError("A synonym must differ from the label wording", 422, code="input")
    if not appears(shown, canonical):
        raise BusinessError("The canonical term must appear on the current exhibit label", 422, code="label_term")
    proof = code(body, "authority_ref")
    duplicate = conn.execute(
        "SELECT 1 FROM label_aliases WHERE work=? AND work_revision=? AND alias_key=? AND canonical_key=?",
        (work_key, revision, label_key(alias), label_key(canonical)),
    ).fetchone()
    if duplicate is not None:
        raise BusinessError("This synonym is already registered for the exhibit label", code="alias_duplicate")
    conn.execute(
        "INSERT INTO label_aliases(work,work_revision,section,canonical,alias,alias_key,canonical_key,"
        "authority_ref,recorded_at) VALUES (?,?,?,?,?,?,?,?,?)",
        (work_key, revision, section or "", canonical, alias, label_key(alias), label_key(canonical),
         proof, now(conn)),
    )
    return {"work": work_key, "work_revision": revision, "section": section, "canonical": canonical,
            "alias": alias, "authority_ref": proof}


def history(conn, body, _role):
    item = catalog.work(conn, code(body, "work"))
    rows = conn.execute(
        "SELECT * FROM label_aliases WHERE work=? ORDER BY work_revision,canonical_key,alias_key",
        (item["code"],),
    )
    entries = []
    for row in rows:
        entries.append({
            "work_revision": row["work_revision"], "section": row["section"] or None,
            "canonical": row["canonical"], "alias": row["alias"], "authority_ref": row["authority_ref"],
            "current": row["work_revision"] == item["revision"],
        })
    return {"work": item["code"], "aliases": entries}
