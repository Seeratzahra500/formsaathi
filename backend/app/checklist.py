"""Checklist items per portal, built from the ingested Documents Required source
(hec_documents_required). Its text is one unstructured paragraph rather than a
clean bullet list once extracted, so items are hand-split from that paragraph's
actual sentences (see ingestion/data/chunks.jsonl, chunk hec_documents_required:p1:99)
rather than parsed at request time — the wording is still the source's own, just
segmented into checkbox-sized items.
"""

from __future__ import annotations

CHECKLISTS: dict[str, list[dict]] = {
    "hec_attestation": [
        {"id": "application_form", "label": "Duly filled-in Application Form and Challan Form (or courier receipt, if applying by courier)", "required": True},
        {"id": "cnic_or_passport", "label": "Clearly visible copy of valid CNIC, or Passport (foreign nationals only)", "required": True},
        {"id": "transcript_and_degree", "label": "Transcript/Result Card submitted together with the degree, even if only the degree needs attestation", "required": True},
        {"id": "professional_registration", "label": "Registration and/or accreditation from the relevant professional body (professional degrees/diplomas only)", "required": False},
        {"id": "authority_letter", "label": "Authority letter from the degree holder, plus the authorized person's attested CNIC copy (only if someone else is submitting on your behalf)", "required": False},
        {"id": "photocopies_for_hec_record", "label": "A set of photocopies of your CNIC/Passport and the documents to be attested, for HEC's record", "required": True},
        {"id": "extra_photocopies", "label": "A second set of photocopies of your educational documents (only if you also want photocopies attested)", "required": False},
        {"id": "legible_photocopies", "label": "Legible photocopies with enough blank space for the Attestation Ticket, signature and stamp", "required": True},
        {"id": "name_mismatch_docs", "label": "Old CNIC copy with father's name / Nikahnama / Marriage Certificate (married female applicants whose degree name doesn't match their current CNIC)", "required": False},
        {"id": "additional_documents", "label": "Any additional documents HEC requests for your specific case", "required": False},
    ]
}


def get_checklist(portal: str) -> list[dict]:
    return CHECKLISTS.get(portal, [])
