from enum import StrEnum


class NodeType(StrEnum):
    INPUT_CONTEXT = "InputContext"
    PROTECTED_SPAN_EXTRACTION = "ProtectedSpanExtraction"
    CONTEXT_TRANSFORMATION = "ContextTransformation"
    CONTEXT_RESTORATION = "ContextRestoration"
    CACHE_LOOKUP = "CacheLookup"
    MODEL_EXECUTION = "ModelExecution"
    DETERMINISTIC_VERIFICATION = "DeterministicVerification"
    SEMANTIC_VERIFICATION = "SemanticVerification"
    ESCALATION = "Escalation"
    ABSTAIN = "Abstain"
    FINALIZATION = "Finalization"


class EdgeType(StrEnum):
    SEQUENCE = "SEQUENCE"
    CACHE_HIT = "CACHE_HIT"
    CACHE_MISS = "CACHE_MISS"
    VERIFIED = "VERIFIED"
    MISSING_EVIDENCE = "MISSING_EVIDENCE"
    RETRY = "RETRY"
    ESCALATE = "ESCALATE"
    REVIEW = "REVIEW"
    ABSTAIN = "ABSTAIN"