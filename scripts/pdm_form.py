"""
pdm_form.py - The PDM questionnaire, written once, in XLSForm style.

Languages: English, French and Congolese Swahili (swc). Swahili is the main
spoken language in North Kivu, so enumerators can read questions aloud as written
instead of translating on the spot (which changes the meaning from one interview
to the next). Swahili terms follow the TWB / CLEAR Global DRC glossary
(glossaries.clearglobal.org/drc), e.g. musaada, kugabula, matunzo, nyumba.
Administrative terms (territoire, zone de santé) are kept in French, as in DRC usage.

Each question is one row of the XLSForm "survey" sheet. Besides the standard
XLSForm columns we keep, for every question:
  - module          : questionnaire section (for the data dictionary)
  - rule_plain      : the constraint / skip logic in plain language
  - cleaning_check  : what clean_pdm.py does with this variable

build_tools.py turns this into tools/questionnaire.xlsx and tools/data_dictionary.xlsx.
Territory and health-zone choice lists are NOT typed here: build_tools.py reads
them from the real DTM file so the codes are always valid pcodes.
"""
from config import DIST_START, PDM_END, PDM_START, RANGES

EN, FR, SW = "English (en)", "Français (fr)", "Kiswahili (swc)"   # swc = Congo Swahili (ISO 639-3)
LANGS = [EN, FR, SW]

lo, hi = RANGES["hh_size"]
plo, phi = RANGES["planned_amount_usd"]
rlo, rhi = RANGES["received_amount_usd"]

CONSENTED = "${consent} = 'yes'"
RECEIVED = CONSENTED + " and ${received_assistance} = 'yes'"
CASH = RECEIVED + " and ${modality} = 'cash'"


def q(type_, name, labels, module, rule_plain="", cleaning_check="", **xls):
    """One questionnaire row.
    labels = (English, French, Swahili). Extra XLSForm columns (required,
    relevant, constraint, choice_filter, ...) are passed as keyword arguments."""
    row = {"type": type_, "name": name, "module": module,
           "rule_plain": rule_plain, "cleaning_check": cleaning_check, **xls}
    for lang, text in zip(LANGS, labels):
        row[f"label::{lang}"] = text
    return row


def msg(en, fr, sw):
    """Constraint message in the three languages."""
    return {f"constraint_message::{lang}": text for lang, text in zip(LANGS, (en, fr, sw))}


NO_LABEL = ("", "", "")

SURVEY = [
    # ---------------------------------------------------------- metadata
    q("start", "start", NO_LABEL, "metadata"),
    q("end", "end", NO_LABEL, "metadata"),
    q("begin_group", "grp_meta",
      ("Interview details", "Détails de l'entretien", "Maelezo ya mahojiano"), "metadata"),
    q("text", "record_id",
      ("Household record ID (from sample list)", "Identifiant du ménage (liste d'échantillon)",
       "Namba ya nyumba (kutoka orodha ya sampuli)"), "metadata",
      "Required. Pseudonymous code from the sample list (e.g. NK-PDM-0001). No names.",
      "Duplicate record_id -> keep first complete submission, drop the others.",
      required="yes"),
    q("text", "enumerator_id",
      ("Enumerator code", "Code de l'enquêteur", "Namba ya mhojaji"), "metadata",
      "Required. Code only (e.g. ENUM-07), never a name.", "", required="yes"),
    q("date", "interview_date",
      ("Date of interview", "Date de l'entretien", "Tarehe ya mahojiano"), "metadata",
      f"Required. Must be within the PDM period {PDM_START} to {PDM_END}.",
      "Outside the PDM period -> set to missing and flag.",
      required="yes",
      constraint=f". >= date('{PDM_START}') and . <= date('{PDM_END}')",
      **msg(f"Date must be between {PDM_START} and {PDM_END}.",
            f"La date doit être comprise entre {PDM_START} et {PDM_END}.",
            f"Tarehe lazima iwe kati ya {PDM_START} na {PDM_END}.")),
    q("select_one territory", "territory", ("Territory", "Territoire", "Territoire"), "metadata",
      "Required. Choose from the DTM list of North Kivu territories.",
      "Not in the DTM territory list -> flag.", required="yes"),
    q("select_one health_zone", "health_zone",
      ("Health zone", "Zone de santé", "Zone de santé"), "metadata",
      "Required. Only health zones of the chosen territory are shown.",
      "Health zone not in the chosen territory -> flag.",
      required="yes", choice_filter="territory = ${territory}"),
    q("text", "locality_code",
      ("Locality (village) code", "Code de la localité (village)", "Namba ya kijiji"),
      "metadata",
      "Required. 2 capital letters + 6 digits (DTM village code, e.g. FL015010). "
      "Must exist in the DTM list for the chosen health zone (checked in cleaning).",
      "Wrong format or not a DTM village of that health zone -> set to missing and flag.",
      required="yes", constraint="regex(., '^[A-Z]{2}[0-9]{6}$')",
      **msg("Code must be 2 capital letters followed by 6 digits.",
            "Le code doit avoir 2 lettres majuscules suivies de 6 chiffres.",
            "Namba lazima iwe na herufi kubwa 2 na tarakimu 6.")),
    q("geopoint", "gps",
      ("GPS location of the interview", "Position GPS de l'entretien", "Mahali pa GPS pa mahojiano"),
      "metadata",
      "Recommended. Must fall inside North Kivu (checked in cleaning). "
      "SENSITIVE: used only for quality checks, removed from shared outputs.",
      "Outside North Kivu -> set to missing and flag. Column dropped from clean_pdm.csv.",
      required="no"),
    q("end_group", "grp_meta", NO_LABEL, "metadata"),

    # ---------------------------------------------------------- consent
    q("select_one yes_no", "consent",
      ("Do you agree to take part in this short survey about the assistance you received? "
       "Your answers are confidential and will not affect your assistance.",
       "Acceptez-vous de participer à cette courte enquête sur l'assistance reçue ? "
       "Vos réponses sont confidentielles et n'affecteront pas votre assistance.",
       "Je, unakubali kushiriki katika utafiti huu mfupi kuhusu musaada uliopokea? "
       "Majibu yako ni siri na hayataathiri musaada wako."),
      "consent",
      "Required. If 'no', the interview ends: every following question is skipped.",
      "consent = no but later answers filled -> blank the later answers.",
      required="yes"),

    # ---------------------------------------------------------- household
    q("begin_group", "grp_hh", ("Household", "Ménage", "Nyumba"), "household", relevant=CONSENTED),
    q("integer", "hh_size",
      ("How many people live in this household (including you)?",
       "Combien de personnes vivent dans ce ménage (vous compris) ?",
       "Watu wangapi wanaishi mu nyumba hii (pamoja na wewe)?"), "household",
      f"Required if consent = yes. Whole number from {lo} to {hi}.",
      f"Outside {lo}-{hi} -> set to missing and flag.",
      required="yes", constraint=f". >= {lo} and . <= {hi}",
      **msg(f"Household size must be between {lo} and {hi}.",
            f"La taille du ménage doit être comprise entre {lo} et {hi}.",
            f"Idadi ya watu wa nyumba lazima iwe kati ya {lo} na {hi}.")),
    q("select_one sex", "hoh_sex",
      ("Sex of the head of household", "Sexe du chef de ménage", "Jinsia ya mkuu wa nyumba (chef de ménage)"),
      "household", "Required if consent = yes.", "", required="yes"),
    q("select_one displacement_status", "displacement_status",
      ("Displacement status of the household", "Statut de déplacement du ménage",
       "Hali ya ukimbizi ya nyumba"), "household",
      "Required if consent = yes.", "", required="yes"),
    q("end_group", "grp_hh", NO_LABEL, "household"),

    # ---------------------------------------------------------- assistance
    q("begin_group", "grp_assist", ("Assistance received", "Assistance reçue", "Musaada uliopokelewa"),
      "assistance", relevant=CONSENTED),
    q("select_one yes_no", "received_assistance",
      ("Did your household receive assistance in the last distribution?",
       "Votre ménage a-t-il reçu l'assistance lors de la dernière distribution ?",
       "Je, nyumba yako ilipokea musaada katika kugabula wa mwisho?"), "assistance",
      "Required if consent = yes. If 'no', skip to the accountability module.",
      "", required="yes"),
    q("select_one modality", "modality",
      ("What type of assistance did you receive?", "Quel type d'assistance avez-vous reçu ?",
       "Ulipokea musaada wa aina gani?"), "assistance",
      "Asked only if assistance was received.", "", required="yes", relevant=RECEIVED),
    q("decimal", "planned_amount_usd",
      ("Planned transfer amount (USD), from the distribution list",
       "Montant prévu du transfert (USD), selon la liste de distribution",
       "Kiasi kilichopangwa (USD), kutoka orodha ya kugabula"), "assistance",
      f"Cash only. Pre-filled from the distribution list. Between {plo} and {phi} USD.",
      f"Outside {plo}-{phi} -> set to missing and flag.",
      required="yes", relevant=CASH, constraint=f". >= {plo} and . <= {phi}",
      **msg(f"Planned amount must be between {plo} and {phi} USD.",
            f"Le montant prévu doit être compris entre {plo} et {phi} USD.",
            f"Kiasi kilichopangwa lazima kiwe kati ya {plo} na {phi} USD.")),
    q("decimal", "received_amount_usd",
      ("How much did you actually receive (USD)?", "Combien avez-vous réellement reçu (USD) ?",
       "Ulipokea kiasi gani kwa kweli (USD)?"), "assistance",
      f"Cash only. Between {rlo} and {rhi} USD.",
      f"Outside {rlo}-{rhi} -> set to missing and flag.",
      required="yes", relevant=CASH, constraint=f". >= {rlo} and . <= {rhi}",
      **msg(f"Received amount must be between {rlo} and {rhi} USD.",
            f"Le montant reçu doit être compris entre {rlo} et {rhi} USD.",
            f"Kiasi ulichopokea lazima kiwe kati ya {rlo} na {rhi} USD.")),
    q("date", "distribution_date",
      ("Date you received the assistance", "Date de réception de l'assistance",
       "Tarehe ulipopokea musaada"), "assistance",
      f"Asked only if assistance was received. Not before {DIST_START} "
      "(start of distributions) and not after the interview date.",
      "Before distributions started or after the interview -> set to missing and flag.",
      required="yes", relevant=RECEIVED,
      constraint=f". >= date('{DIST_START}') and . <= ${{interview_date}}",
      **msg("Date must be after distributions started and before the interview.",
            "La date doit être après le début des distributions et avant l'entretien.",
            "Tarehe lazima iwe baada ya kuanza kwa kugabula na kabla ya mahojiano.")),
    q("end_group", "grp_assist", NO_LABEL, "assistance"),

    # ---------------------------------------------------------- use of assistance
    q("select_multiple use", "assistance_use",
      ("What did your household use the assistance for? (select all that apply)",
       "À quoi votre ménage a-t-il utilisé l'assistance ? (plusieurs réponses possibles)",
       "Nyumba yako ilitumia musaada kwa nini? (chagua yote yanayohusika)"),
      "use", "Asked only if assistance was received. At least one answer.",
      "", required="yes", relevant=RECEIVED),
    q("text", "assistance_use_other",
      ("Other use, please specify", "Autre utilisation, préciser", "Matumizi yengine, eleza"),
      "use", "Asked only if 'other' was selected. Do not record names or personal details.",
      "", relevant="selected(${assistance_use}, 'other')"),

    # ---------------------------------------------------------- satisfaction
    q("select_one likert5", "satisfaction",
      ("Overall, how satisfied are you with the assistance? (1 = very dissatisfied, 5 = very satisfied)",
       "Dans l'ensemble, êtes-vous satisfait de l'assistance ? (1 = très insatisfait, 5 = très satisfait)",
       "Musahada ya patagini njo una penda? (1 = sifurahi hata kidogo, 5 = nafurahi sana)"),
      "satisfaction", "Asked only if assistance was received. Score 1 to 5.",
      "Outside 1-5 -> set to missing and flag.", required="yes", relevant=RECEIVED),

    # ---------------------------------------------------------- safety
    q("select_one yes_no_pnta", "safe_to_site",
      ("Did you feel safe travelling TO the distribution site?",
       "Vous êtes-vous senti en sécurité en allant AU site de distribution ?",
       "Je, ulijisikia salama ukienda KWENYE eneo la kugabula?"), "safety",
      "Asked only if assistance was received. No follow-up details are recorded "
      "(protection-sensitive: refer to the protection focal point instead).",
      "", required="yes", relevant=RECEIVED),
    q("select_one yes_no_pnta", "safe_at_site",
      ("Did you feel safe AT the distribution site?",
       "Vous êtes-vous senti en sécurité SUR le site de distribution ?",
       "Je, ulijisikia salama UKIWA katika eneo la kugabula?"), "safety",
      "Asked only if assistance was received.", "", required="yes", relevant=RECEIVED),
    q("select_one yes_no_pnta", "safe_from_site",
      ("Did you feel safe travelling home FROM the distribution site?",
       "Vous êtes-vous senti en sécurité en rentrant DU site de distribution ?",
       "Je, ulijisikia salama ukirudi nyumbani KUTOKA eneo la kugabula?"), "safety",
      "Asked only if assistance was received.", "", required="yes", relevant=RECEIVED),

    # ---------------------------------------------------------- accountability
    q("begin_group", "grp_aap", ("Accountability", "Redevabilité", "Uwajibikaji"),
      "accountability", relevant=CONSENTED),
    q("select_one yes_no", "knows_cfm",
      ("Do you know how to make a complaint or give feedback about this assistance?",
       "Savez-vous comment déposer une plainte ou donner un avis sur cette assistance ?",
       "Je, unajua jinsi ya kutoa malalamiko ama maoni kuhusu musaada huu?"),
      "accountability", "Required if consent = yes (asked to everyone, even if not assisted).",
      "", required="yes"),
    q("select_one yes_no", "complained",
      ("Have you made a complaint or given feedback?", "Avez-vous déposé une plainte ou donné un avis ?",
       "Je, umewahi kutoa malalamiko ama maoni?"), "accountability",
      "Asked only if the household knows the complaint mechanism.",
      "", required="yes", relevant="${knows_cfm} = 'yes'"),
    q("select_one resolved", "complaint_resolved",
      ("Was your complaint resolved?", "Votre plainte a-t-elle été résolue ?",
       "Je, malalamiko yako yalitatuliwa?"), "accountability",
      "Asked only if the household complained.", "", required="yes",
      relevant="${complained} = 'yes'"),
    q("end_group", "grp_aap", NO_LABEL, "accountability"),

    q("note", "end_note", ("Thank you for your time.", "Merci pour votre temps.",
                           "Asante kwa muda wako."), "end"),
]

# (list_name, name, English, French, Swahili)
CHOICES = [
    ("yes_no", "yes", "Yes", "Oui", "Ndiyo"),
    ("yes_no", "no", "No", "Non", "Hapana"),
    ("yes_no_pnta", "yes", "Yes", "Oui", "Ndiyo"),
    ("yes_no_pnta", "no", "No", "Non", "Hapana"),
    ("yes_no_pnta", "pnta", "Prefer not to answer", "Préfère ne pas répondre", "Sipendi kujibiya"),
    ("sex", "female", "Female", "Femme", "Mwanamuke"),
    ("sex", "male", "Male", "Homme", "Mwanaume"),
    ("displacement_status", "idp", "Internally displaced (IDP)", "Déplacé interne (PDI)",
     "Mukimbizi (déplacé)"),
    ("displacement_status", "returnee", "Returnee", "Retourné", "Aliyerudi nyumbani (retourné)"),
    ("displacement_status", "host", "Host community", "Communauté hôte", "Jamii ya wenyeji (communauté hôte)"),
    ("modality", "cash", "Cash", "Espèces", "Makuta"),
    ("modality", "in_kind", "In-kind", "En nature", "Vitu"),
    ("use", "food", "Food", "Nourriture", "Chakula"),
    ("use", "health", "Health care", "Soins de santé", "Matunzo"),
    ("use", "education", "School fees / education", "Frais scolaires / éducation", "Minerval / makuta ya masomo"),
    ("use", "shelter_rent", "Shelter / rent", "Abri / loyer", "Makuta yakulipa Nyumba / Makuta ya louyer, Numba ya kupanga"),
    ("use", "wash_hygiene", "Water, hygiene items", "Eau, articles d'hygiène", "Maji, vifaa vya usafi"),
    ("use", "debt", "Repay debt", "Rembourser une dette", "Kulipa deni"),
    ("use", "livelihood", "Livelihood / small business", "Moyens de subsistance / petit commerce",
     "Riziki / biashara ndogo"),
    ("use", "other", "Other", "Autre", "Yengine"),
    ("likert5", "1", "1 - Very dissatisfied", "1 - Très insatisfait", "1 - Sifurahi hata kidogo"),
    ("likert5", "2", "2 - Dissatisfied", "2 - Insatisfait", "2 - Sifurahi"),
    ("likert5", "3", "3 - Neutral", "3 - Neutre", "3 - Kawaida"),
    ("likert5", "4", "4 - Satisfied", "4 - Satisfait", "4 - Nafurahi"),
    ("likert5", "5", "5 - Very satisfied", "5 - Très satisfait", "5 - Nafurahi sana"),
    ("resolved", "yes", "Yes, resolved", "Oui, résolue", "Ndiyo, yalitatuliwa"),
    ("resolved", "no", "No, not resolved", "Non, pas résolue", "Hapana, hayakutatuliwa"),
    ("resolved", "pending", "Still pending", "Toujours en cours", "Bado yanashughulikiwa"),
]
CHOICE_COLS = ["list_name", "name"] + [f"label::{lang}" for lang in LANGS]

# Choice values for select_multiple 'use' (the generator and cleaning need them)
USE_OPTIONS = [c[1] for c in CHOICES if c[0] == "use"]

# Questions skipped when consent = 'no' (everything after consent except notes/groups)
_idx = [r["name"] for r in SURVEY].index("consent")
POST_CONSENT_VARS = [r["name"] for r in SURVEY[_idx + 1:]
                     if r["type"] not in ("begin_group", "end_group", "note")]
