"""
indicator_defs.py - Indicator reference sheet (Performance Indicator Reference style).

Written as data so that:
  - build_tools.py exports it to tools/indicators.xlsx
  - compute_indicators.py loops over the same codes, so every number in the
    learning product traces back to one definition here.

"Respondents" = interviewed households that gave consent (consent = yes).
"Recipients"  = respondents who confirm they received assistance.
"""

DISAGG = "Territory; sex of head of household; displacement status (IDP / returnee / host)"

INDICATORS = [
    dict(code="IND01", name="Households targeted vs reached",
         definition="Number of households on the PDM sample list (targeted) compared with the number "
                    "interviewed who confirm they received assistance (reached).",
         formula="reached / targeted x 100",
         numerator="Respondents with received_assistance = yes",
         denominator="Households on the sample list (sample_list.csv)",
         unit="count and %", source="sample_list.csv, clean_pdm.csv"),
    dict(code="IND02", name="Receipt rate",
         definition="% of respondents who confirm their household received the planned assistance.",
         formula="count(received_assistance = yes) / count(respondents) x 100",
         numerator="Respondents with received_assistance = yes",
         denominator="Respondents (consent = yes) with a valid answer to received_assistance",
         unit="%", source="clean_pdm.csv"),
    dict(code="IND03", name="Average transfer amount received vs planned (cash)",
         definition="Mean USD amount received compared with mean USD amount planned, among cash "
                    "recipients with both amounts valid. Also reported: % who received the full amount.",
         formula="mean(received_amount_usd) vs mean(planned_amount_usd); "
                 "ratio = sum(received) / sum(planned) x 100",
         numerator="Sum of received_amount_usd (cash recipients, both amounts valid)",
         denominator="Sum of planned_amount_usd (same households)",
         unit="USD and %", source="clean_pdm.csv"),
    dict(code="IND04", name="Satisfaction (% satisfied)",
         definition="% of recipients who rate the assistance 4 or 5 on a 1-5 scale.",
         formula="count(satisfaction in 4,5) / count(valid satisfaction) x 100",
         numerator="Recipients with satisfaction = 4 or 5",
         denominator="Recipients with a valid satisfaction score (1-5)",
         unit="%", source="clean_pdm.csv"),
    dict(code="IND05a", name="% who know the complaint and feedback mechanism",
         definition="% of respondents who know how to make a complaint or give feedback.",
         formula="count(knows_cfm = yes) / count(valid knows_cfm) x 100",
         numerator="Respondents with knows_cfm = yes",
         denominator="Respondents with a valid answer to knows_cfm",
         unit="%", source="clean_pdm.csv"),
    dict(code="IND05b", name="% who made a complaint",
         definition="% of respondents who made a complaint or gave feedback. Respondents who do not know "
                    "the mechanism were not asked (skip logic) and are counted as 'did not complain'.",
         formula="count(complained = yes) / count(valid knows_cfm) x 100",
         numerator="Respondents with complained = yes",
         denominator="Respondents with a valid answer to knows_cfm",
         unit="%", source="clean_pdm.csv"),
    dict(code="IND05c", name="% of complaints resolved",
         definition="% of respondents who complained and say the complaint was resolved "
                    "('pending' is reported separately).",
         formula="count(complaint_resolved = yes) / count(complained = yes) x 100",
         numerator="Complainants with complaint_resolved = yes",
         denominator="Respondents with complained = yes",
         unit="%", source="clean_pdm.csv"),
    dict(code="IND06", name="Use of assistance",
         definition="% of recipients reporting each use of the assistance (multiple answers: "
                    "percentages can add up to more than 100%).",
         formula="count(assistance_use contains X) / count(recipients answering) x 100, for each option X",
         numerator="Recipients who selected option X",
         denominator="Recipients with at least one use recorded",
         unit="% per option", source="clean_pdm.csv"),
    dict(code="IND07", name="Safety during distribution",
         definition="% of recipients who felt safe on all three legs: travelling to, at, and "
                    "returning from the distribution site.",
         formula="count(safe_to = yes AND safe_at = yes AND safe_from = yes) / count(recipients "
                 "answering all three) x 100",
         numerator="Recipients answering 'yes' to all three safety questions",
         denominator="Recipients with a valid answer to all three ('prefer not to answer' excluded)",
         unit="%", source="clean_pdm.csv"),
    dict(code="IND08", name="PDM response rate",
         definition="% of households on the sample list that were interviewed and gave consent.",
         formula="count(respondents) / count(sample list) x 100",
         numerator="Unique respondents (consent = yes) after removing duplicates",
         denominator="Households on the sample list",
         unit="%", source="sample_list.csv, clean_pdm.csv"),
    dict(code="IND09a", name="Records with at least one data error",
         definition="% of raw submissions that needed at least one correction or removal during cleaning.",
         formula="count(distinct record rows in cleaning_log) / count(raw rows) x 100",
         numerator="Raw rows with at least one entry in cleaning_log.csv",
         denominator="Rows in raw_pdm.csv",
         unit="%", source="raw_pdm.csv, cleaning_log.csv"),
    dict(code="IND09b", name="Missingness per variable",
         definition="% of applicable records with a missing value, per variable, after cleaning. "
                    "'Applicable' follows the skip logic (e.g. amounts only for cash recipients).",
         formula="count(missing where applicable) / count(applicable) x 100",
         numerator="Applicable records with the variable missing",
         denominator="Records where the question applies (skip logic)",
         unit="% per variable", source="clean_pdm.csv"),
]

for ind in INDICATORS:
    ind.setdefault("disaggregation", DISAGG)
    ind.setdefault("frequency", "Each PDM round")
