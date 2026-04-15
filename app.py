#!/usr/bin/env python3
from __future__ import annotations

import io
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Dict, List, Tuple

import pandas as pd
import streamlit as st


EXPECTED_FILES = {
    "Labor_NGS-Analysen.csv",
    "Zyto.csv",
    "Auswertung_NGS_Ergebnisse.csv",
    "Vidierung_NGS_Ergebnisse.csv",
}


@dataclass(frozen=True)
class MatchRule:
    column: str
    pattern: str


@dataclass(frozen=True)
class CountRule:
    message: str
    unique_column: str
    matches: Tuple[MatchRule, ...]


COUNT_RULES: Dict[str, Tuple[CountRule, ...]] = {
    "Labor_NGS-Analysen.csv": (
        CountRule(
            message="Die Anzahl von Genom Analysen ist",
            unique_column="ID Familie",
            matches=(MatchRule("Analyse", "Genom"),),
        ),
        CountRule(
            message="Die Anzahl von Exom Analysen ist",
            unique_column="ID Familie",
            matches=(MatchRule("Analyse", "Exom"),),
        ),
        CountRule(
            message="Die Anzahl von Cancer Panel Analysen ist",
            unique_column="ID Familie",
            matches=(MatchRule("Analyse", "CancerPanel"),),
        ),
    ),
    "Zyto.csv": (
        CountRule(
            message="Die Anzahl von Offenen Zytoanalysen ist",
            unique_column="ID Ergebnis",
            matches=(MatchRule("Status Analyse", r"Anforderung|Bearbeitung"),),
        ),
        CountRule(
            message="Die Anzahl von geschriebenen Zytogutachten ist",
            unique_column="ID Ergebnis",
            matches=(
                MatchRule("Status Analyse", r"Abgeschlossen"),
                MatchRule("Status Ergebnis", r"Gutachten steht aus"),
            ),
        ),
        CountRule(
            message="Die Anzahl von Zytogutachten zum vidieren ist",
            unique_column="ID Ergebnis",
            matches=(
                MatchRule("Status Analyse", r"Abgeschlossen"),
                MatchRule("Status Ergebnis", r"Vidierung1/Auswerter2 steht aus"),
            ),
        ),
    ),
    "Auswertung_NGS_Ergebnisse.csv": (
        CountRule(
            message="Die Anzahl der austehenden Genom Analysen ist",
            unique_column="ID Ergebnis",
            matches=(MatchRule("Analysebezeichnung", "Genom"),),
        ),
        CountRule(
            message="Die Anzahl der austehenden Exom Analysen ist",
            unique_column="ID Ergebnis",
            matches=(MatchRule("Analysebezeichnung", "Exom"),),
        ),
        CountRule(
            message="Die Anzahl der austehenden Cancer Panel Analysen ist",
            unique_column="ID Ergebnis",
            matches=(MatchRule("Analysebezeichnung", "CancerPanel"),),
        ),
    ),
    "Vidierung_NGS_Ergebnisse.csv": (
        CountRule(
            message="Die Anzahl der viderten Genom Analysen ist",
            unique_column="ID Ergebnis",
            matches=(MatchRule("Analyse", "Genom"),),
        ),
        CountRule(
            message="Die Anzahl der viderten Exom Analysen ist",
            unique_column="ID Ergebnis",
            matches=(MatchRule("Analyse", "Exom"),),
        ),
        CountRule(
            message="Die Anzahl der viderten Cancer Panel Analysen ist",
            unique_column="ID Ergebnis",
            matches=(MatchRule("Analyse", "CancerPanel"),),
        ),
    ),
}


def read_uploaded_csv(uploaded_file) -> pd.DataFrame:
    content = uploaded_file.getvalue()
    return pd.read_csv(io.BytesIO(content), sep=";")


def build_mask(df: pd.DataFrame, match_rules: Tuple[MatchRule, ...]) -> pd.Series:
    mask = pd.Series(True, index=df.index)

    for rule in match_rules:
        if rule.column not in df.columns:
            raise KeyError(f"Missing required column: {rule.column}")
        mask &= df[rule.column].astype(str).str.contains(rule.pattern, na=False, regex=True)

    return mask


def apply_count_rules(df: pd.DataFrame, rules: Tuple[CountRule, ...]) -> List[str]:
    output_lines: List[str] = []

    for rule in rules:
        if rule.unique_column not in df.columns:
            raise KeyError(f"Missing required column: {rule.unique_column}")

        mask = build_mask(df, rule.matches)
        count = df.loc[mask, rule.unique_column].nunique()
        output_lines.append(f"{rule.message}: {count}")

    return output_lines


def compute_counts(uploaded_files) -> Dict[str, List[str]]:
    results: Dict[str, List[str]] = {}

    for uploaded_file in sorted(uploaded_files, key=lambda item: item.name):
        filename = uploaded_file.name
        if filename not in COUNT_RULES:
            continue

        df = read_uploaded_csv(uploaded_file)
        results[filename] = apply_count_rules(df, COUNT_RULES[filename])

    return results


def build_download_text(results: Dict[str, List[str]]) -> str:
    created_utc = datetime.now(timezone.utc).isoformat()
    lines: List[str] = [f"created_utc: {created_utc}", ""]

    for filename in sorted(results):
        lines.append(f"[{filename}]")
        lines.extend(results[filename])
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def render_results(results: Dict[str, List[str]]) -> None:
    st.subheader("Results")

    for filename in sorted(results):
        with st.expander(filename, expanded=True):
            for line in results[filename]:
                st.write(line)


def main() -> None:
    st.set_page_config(page_title="QualiCount", layout="centered")

    st.title("QualiCount")
    st.write("Upload one or more CSV files and calculate the designated counts.")

    st.markdown(
        """
**Expected filenames**
- `Labor_NGS-Analysen.csv`
- `Zyto.csv`
- `Auswertung_NGS_Ergebnisse.csv`
- `Vidierung_NGS_Ergebnisse.csv`
"""
    )

    uploaded_files = st.file_uploader(
        "Upload CSV files",
        type=["csv"],
        accept_multiple_files=True,
    )

    if not uploaded_files:
        st.info("Please upload at least one CSV file.")
        return

    uploaded_names = {file.name for file in uploaded_files}
    recognized_files = sorted(uploaded_names & EXPECTED_FILES)
    missing_files = sorted(EXPECTED_FILES - uploaded_names)
    unexpected_files = sorted(uploaded_names - EXPECTED_FILES)

    if recognized_files:
        st.success("Recognized files:\n\n- " + "\n- ".join(recognized_files))

    if missing_files:
        st.info("Not uploaded:\n\n- " + "\n- ".join(missing_files))

    if unexpected_files:
        st.warning(
            "These files will be ignored because their names do not match the expected filenames:\n\n- "
            + "\n- ".join(unexpected_files)
        )

    if st.button("Count", type="primary"):
        try:
            results = compute_counts(uploaded_files)

            if not results:
                st.error("No valid expected files were found among the uploaded files.")
                return

            render_results(results)

            download_text = build_download_text(results)
            st.download_button(
                label="Download results as TXT",
                data=download_text,
                file_name="qualicount_results.txt",
                mime="text/plain",
            )

        except Exception as exc:
            st.error(f"Processing failed: {exc}")


if __name__ == "__main__":
    main()