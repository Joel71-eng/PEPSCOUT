"""Fixed wording. These strings are deliberately NOT configurable.

Golden rule: a prediction is a hypothesis, never a result.
"""

DISCLAIMER = (
    "All values in this report are computational predictions or heuristic design "
    "flags, not experimental results. They are hypotheses for supervised "
    "laboratory testing. They do not show that any peptide is effective, "
    "non-toxic, producible or degradable. Laboratory work needs supervision and "
    "approval from your institution's biosafety process."
)


def predicted_by(provenance: dict) -> str:
    """One line naming every tool and version behind the predicted values (shown on every results page)."""
    tools = [f"{p['tool']} v{p['version']} ({p['target']})" for p in provenance.get("predictors", []) if p.get("available", True)]
    return f"Predicted with: {', '.join(tools) or 'no predictor'}; PepScout {provenance.get('pepscout_version', '?')}."

FATE_SENTENCE = (
    "Design flag from literature-based patterns; not a prediction of "
    "real-world degradation."
)

GUT_SENTENCE = (
    "Heuristic liability score from simplified protease cut-site rules; "
    "not a measure of stability."
)

SAFETY_PROXY_SENTENCE = (
    "Haemolysis proxy is a heuristic from hydrophobicity and amphipathicity, "
    "not a validated predictor. Use a real tool or an assay before trusting it."
)

DETECT_SENTENCE = (
    "Candidate signature fragments for detection in feed, water or early "
    "samples; a peptide designed to degrade may lose them in tissue."
)

NOT_AVAILABLE = "NA"


PANEL_NAMES = {"klebsiella": "Klebsiella pneumoniae (all strains)", "ecoli": "Escherichia coli (counter-screen)"}
