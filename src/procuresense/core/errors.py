"""Typed errors. Tools catch these and turn them into an envelope with
status 'error' or 'needs_human_review'. Nothing should crash the MCP server."""


class ProcureSenseError(Exception):
    """Base class for all our errors."""


class DocumentNotFound(ProcureSenseError):
    def __init__(self, doc_id: str):
        super().__init__(f"document not found: {doc_id}")
        self.doc_id = doc_id


class ParseError(ProcureSenseError):
    """A document exists but could not be read."""


class SchemaError(ProcureSenseError):
    """Input or output did not match the expected schema."""


class LLMError(ProcureSenseError):
    """The LLM call failed or kept returning invalid output."""


class InsufficientEvidence(ProcureSenseError):
    """There is not enough evidence to answer. The tool should abstain."""