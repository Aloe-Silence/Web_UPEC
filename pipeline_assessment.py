"""Input-state handling and discrete transitional susceptibility windows."""

PROTECTION_LABELS = {
    "Low": "Adequate protection",
    "High": "Inadequate protection",
}


def input_state_label(node_id, state):
    return PROTECTION_LABELS.get(state, state) if node_id == "X15" else state


def model_state_id(node_id, state):
    """Resolve a displayed input state to its model outcome identifier."""
    if node_id == "X15":
        return {label: key for key, label in PROTECTION_LABELS.items()}.get(state, state)
    return state


def dominance_margin(frame):
    """D(t) = P_M(t) - max(P_L(t), P_H(t)); never round before comparing."""
    return frame["Moderate"] - frame[["Low", "High"]].max(axis=1)


def identify_tsw_periods(frame):
    """Return every contiguous run with D >= 0, including ties and single slices.

    Boundaries are sampled years, not interpolated crossings. Runs touching the
    horizon do not establish when dominance began before, or ends after, it.
    """
    if frame.empty:
        return []
    probabilities = frame[["Low", "Moderate", "High"]]
    if probabilities.isna().any().any() or not (
        probabilities.ge(0) & probabilities.le(1)
    ).all().all():
        raise ValueError("TSW requires finite probabilities between zero and one.")
    if not probabilities.sum(axis=1).sub(1).abs().le(1e-6).all():
        raise ValueError("Corrosion-state probabilities must sum to one.")
    if frame["Year"].isna().any() or not frame["Year"].diff().dropna().gt(0).all():
        raise ValueError("TSW years must be present and strictly increasing.")
    positions = [i for i, value in enumerate(dominance_margin(frame).ge(0)) if value]
    runs = []
    for position in positions:
        if runs and position == runs[-1][-1] + 1:
            runs[-1].append(position)
        else:
            runs.append([position])
    return [
        {"start": int(frame.iloc[run[0]]["Year"]),
         "end": int(frame.iloc[run[-1]]["Year"]), "points": len(run)}
        for run in runs
    ]
