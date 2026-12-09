# Copyright 2026 DATA @ UHN. See the NOTICE file
# distributed with this work for additional information
# regarding copyright ownership.
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Builds the front door schema, resources/.../Schemas/frontDoor.json, from the MCA Front Door logic and triggers
specification. The FD numbers of that specification are kept on each question as `specificationId`.

Run from the repository root:
    python3 tools/build_front_door_schema.py resources/src/main/resources/SLING-INF/content/Schemas/frontDoor.json
"""

import json
import sys

FORM = "frontDoor"

# The TAHSN members, as the institution pickers offer them. To be confirmed against TAHSN's current list.
TAHSN = [
    ("baycrest", "Baycrest"),
    ("camh", "Centre for Addiction and Mental Health"),
    ("holland-bloorview", "Holland Bloorview Kids Rehabilitation Hospital"),
    ("humber-river", "Humber River Health"),
    ("michael-garron", "Michael Garron Hospital"),
    ("north-york-general", "North York General Hospital"),
    ("scarborough-health", "Scarborough Health Network"),
    ("sinai-health", "Sinai Health"),
    ("sickkids", "The Hospital for Sick Children"),
    ("sunnybrook", "Sunnybrook Health Sciences Centre"),
    ("trillium", "Trillium Health Partners"),
    ("unity-health", "Unity Health Toronto"),
    ("uhn", "University Health Network"),
    ("u-of-t", "University of Toronto"),
    ("womens-college", "Women's College Hospital"),
]
NOT_TAHSN = ("not-tahsn", "An organization that is not a TAHSN member")


# --- Questions -------------------------------------------------------------------------------------------------

def option(value, label):
    return {"jcr:primaryType": "sch:AnswerOption", "value": value, "label": label}


# How many values an answer takes, as (minAnswers, maxAnswers); 0 leaves that end open
ONE = (1, 1)
AT_LEAST_ONE = (1, 0)
ANY_NUMBER = (0, 0)


def question(spec, text, data_type="text", options=(), answers=ONE, condition=None, description=None):
    node = {"jcr:primaryType": "sch:Question", "specificationId": spec, "text": text, "dataType": data_type,
            "minAnswers": answers[0], "maxAnswers": answers[1]}
    if description:
        node["description"] = description
    for index, (value, label) in enumerate(options):
        node[f"option{index + 1}"] = option(value, label)
    if condition:
        node["cond:condition"] = condition
    return node


def yes_no(spec, text, **kwargs):
    return question(spec, text, "boolean", **kwargs)


def institution(spec, text, extra=(), **kwargs):
    return question(spec, text, options=TAHSN + list(extra), **kwargs)


def section(title, items, description=None, condition=None):
    node = {"jcr:primaryType": "sch:Section", "title": title}
    if description:
        node["description"] = description
    if condition:
        node["cond:condition"] = condition
    node.update(items)
    return node


def exit_section(description, condition):
    return section("Outside the multi-centre agreement", {}, description, condition)


# --- Conditions ------------------------------------------------------------------------------------------------

def operand(values, source=None, aggregate=None):
    node = {"jcr:primaryType": "cond:ConditionOperand", "value": values}
    if source:
        node["source"] = source
    if aggregate:
        node["aggregate"] = aggregate
    return node


def compare(path, comparator, values=(), aggregate=None):
    return {"jcr:primaryType": "cond:SingleCondition", "comparator": comparator,
            "operandA": operand([f"{FORM}/{path}"], "answer", aggregate),
            "operandB": operand(list(values))}


def group(conditions, require_all):
    node = {"jcr:primaryType": "cond:ConditionGroup", "requireAll": require_all}
    for index, condition in enumerate(conditions):
        node[f"condition{index + 1}"] = condition
    return node


def all_of(*conditions):
    return group(conditions, True)


def any_of(*conditions):
    return group(conditions, False)


def answered(path, value):
    return compare(path, "equals", [value])


# Paths of the questions the conditions name
INSTITUTIONS = "scope/institutions"
ACKNOWLEDGED = "scope/acknowledgement"
REGISTRY = "scope/registryOnly"
ENROLMENT = "leadSite/prospective"
IN_PROSPECTIVE = "prospective/"
IN_RETROSPECTIVE = "retrospective/"

# Two or more TAHSN institutions: two picks that are all TAHSN, or three picks, of which at most one is not
AT_LEAST_TWO_TAHSN = any_of(
    all_of(compare(INSTITUTIONS, "greater or equal", [2], "count"),
           compare(INSTITUTIONS, "excludes", [NOT_TAHSN[0]])),
    compare(INSTITUTIONS, "greater or equal", [3], "count"))
FEWER_THAN_TWO_TAHSN = any_of(
    compare(INSTITUTIONS, "less or equal", [1], "count"),
    all_of(compare(INSTITUTIONS, "less or equal", [2], "count"),
           compare(INSTITUTIONS, "includes", [NOT_TAHSN[0]])))
RESEARCH = answered(ACKNOWLEDGED, "research")
IN_SCOPE = all_of(RESEARCH, AT_LEAST_TWO_TAHSN, answered(REGISTRY, False))
# Where the third-party pharma questions end without an exit, and the role of each site is asked: no company is
# involved, or one is and is not the sponsor
PHARMA_RESOLVED = any_of(answered(IN_PROSPECTIVE + "thirdPartyPharma", False),
                         answered(IN_PROSPECTIVE + "pharmaSponsor", False))

ROLES = [
    ("subSite", "Sub-site"),
    ("recruitmentConsent", "Recruitment and consent"),
    ("analysis", "Analysis (involved in publication)"),
    ("feeForService", "Fee for service"),
    ("postersOnly", "Posters only"),
    ("otherRole", "Other, or not sure"),
]


# --- The form --------------------------------------------------------------------------------------------------

scope = section("Scope", {
    "acknowledgement": question(
        "FD-01", "Is this project a research activity (a study or a service)?",
        description="This front door is for research activities. A quality improvement or quality assurance "
        "(QI/QA) project follows a different pathway.",
        options=[("research", "Yes, it is a research activity"),
                 ("qi-qa", "No, it is quality improvement or quality assurance")]),
    "qiQa": section(
        "A different pathway", {},
        "Quality improvement and quality assurance projects do not go through this front door.",
        answered(ACKNOWLEDGED, "qi-qa")),
    "institutions": institution(
        "FD-02", "Which institutions will take part in this study? Select all that apply.",
        extra=[NOT_TAHSN], answers=AT_LEAST_ONE, condition=RESEARCH),
    "singleInstitution": exit_section(
        "A study with fewer than two TAHSN institutions goes through each institution's standard research "
        "review.", all_of(RESEARCH, FEWER_THAN_TWO_TAHSN)),
    "registryOnly": yes_no(
        "FD-03", "Is this project only a registry?",
        description="Select No if it also involves other study activities.",
        condition=all_of(RESEARCH, AT_LEAST_TWO_TAHSN)),
    "registry": exit_section(
        "A registry goes through the registry governance pathway.",
        all_of(RESEARCH, AT_LEAST_TWO_TAHSN, answered(REGISTRY, True))),
})

lead_site = section("Lead site and enrolment", {
    "grantRecipient": yes_no(
        "FD-04", "Does one of the participating institutions receive the grant funding for this project "
        "directly from the funder?"),
    "grantRecipientInstitution": institution(
        "FD-04", "Which institution receives the grant funding?",
        condition=answered("leadSite/grantRecipient", True)),
    "protocolBySingleInstitution": yes_no(
        "FD-05", "Was the protocol written by a single institution?",
        description="For non-clinical work, the scope of work or the research plan.",
        condition=answered("leadSite/grantRecipient", False)),
    "protocolInstitution": institution(
        "FD-05", "Which institution wrote it?",
        condition=answered("leadSite/protocolBySingleInstitution", True)),
    "agreedLeadSite": institution(
        "FD-06", "Which institution have the investigators agreed will lead this study?",
        description="Choose Not decided yet if there is no agreement yet.",
        extra=[("not-decided", "Not decided yet")],
        condition=answered("leadSite/protocolBySingleInstitution", False)),
    "prospective": yes_no(
        "FD-07", "Will participants be recruited into this study going forward (prospective enrolment)?",
        description="Select No if the study only uses data or materials that already exist."),
}, condition=IN_SCOPE)

out_of_scope = "A study testing {} is outside the scope of this front door."

prospective = section("Prospective study", {
    "drug": question(
        "FD-08", "Will participants be given a drug (a pharmaceutical or biological product) in this study?",
        description="Choose the option that fits best.",
        options=[("investigational", "Yes, an unapproved or unlicensed drug (investigational product)"),
                 ("off-label", "Yes, an approved drug used differently from its approval (off-label or novel use)"),
                 ("standard-care", "Yes, an approved drug used strictly as authorized (standard care)"),
                 ("none", "No drug is given"),
                 ("not-sure", "Not sure")]),
    "naturalHealthProduct": question(
        "FD-09", "Does this study test a natural health product for a therapeutic claim, or use one outside its "
        "standard conditions?",
        options=[("yes", "Yes"), ("no", "No"), ("not-sure", "Not sure")],
        condition=compare(IN_PROSPECTIVE + "drug", "is not empty")),
    "naturalHealthProductExit": exit_section(
        out_of_scope.format("a natural health product this way"),
        answered(IN_PROSPECTIVE + "naturalHealthProduct", "yes")),
    "investigationalDevice": yes_no(
        "FD-10", "Does this study test a Class II, III or IV medical device outside its licensed intended use?",
        condition=compare(IN_PROSPECTIVE + "naturalHealthProduct", "includes any", ["no", "not-sure"])),
    "investigationalDeviceExit": exit_section(
        out_of_scope.format("a medical device outside its licensed intended use"),
        answered(IN_PROSPECTIVE + "investigationalDevice", True)),
    "thirdPartyPharma": yes_no(
        "FD-11", "Is a pharmaceutical company, other than the participating institutions, involved in this "
        "study?",
        description="For example as the sponsor, a funder, or the supplier of the study drug.",
        condition=answered(IN_PROSPECTIVE + "investigationalDevice", False)),
    "pharmaSponsor": yes_no(
        "FD-12", "Is the pharmaceutical company the sponsor of this clinical trial?",
        description="The sponsor is the party responsible for starting, managing or financing the trial.",
        condition=answered(IN_PROSPECTIVE + "thirdPartyPharma", True)),
    "pharmaSponsorExit": exit_section(
        "A clinical trial sponsored by a pharmaceutical company goes through each institution's standard "
        "clinical trial review.", answered(IN_PROSPECTIVE + "pharmaSponsor", True)),
    "pharmaFunding": yes_no(
        "FD-13", "Is the pharmaceutical company providing funding for this study?",
        condition=answered(IN_PROSPECTIVE + "pharmaSponsor", False)),
    "pharmaFundingInstitution": institution(
        "FD-13", "Which institution receives the funding?",
        condition=answered(IN_PROSPECTIVE + "pharmaFunding", True)),
    "grantFunded": yes_no(
        "FD-14", "Is this study funded by a grant?",
        condition=answered(IN_PROSPECTIVE + "pharmaFunding", False)),
    "grantFundedInstitution": institution(
        "FD-14", "Which institution receives the grant?",
        condition=answered(IN_PROSPECTIVE + "grantFunded", True)),
    "pharmaDrug": question(
        "FD-15", "Is the pharmaceutical company providing the study drug?",
        options=[("yes", "Yes"), ("no", "No"), ("not-sure", "Not sure")],
        condition=answered(IN_PROSPECTIVE + "pharmaSponsor", False)),
    "integratedStudy": yes_no(
        "FD-16", "Is the drug or device being tested as part of one integrated study run across institutions?",
        description="In an integrated study, each institution carries out part of the same study.",
        condition=answered(IN_PROSPECTIVE + "pharmaDrug", "yes")),
    "testedAtSeveral": yes_no(
        "FD-17", "Is the drug or device being tested at more than one TAHSN institution?",
        condition=answered(IN_PROSPECTIVE + "integratedStudy", True)),
    "testingInstitution": institution(
        "FD-17", "At which institution is it tested?",
        condition=answered(IN_PROSPECTIVE + "testedAtSeveral", False)),
    "majorityTestingInstitution": institution(
        "FD-18", "Which institution will account for most of the drug or device testing?",
        condition=answered(IN_PROSPECTIVE + "testedAtSeveral", True)),
    "roles": section(
        "What each institution will do",
        {name: institution("FD-19", f"Which institutions take this role: {label.lower()}?",
                           extra=[NOT_TAHSN], answers=ANY_NUMBER)
         for name, label in ROLES},
        "Select every institution for each role it takes.", PHARMA_RESOLVED),
    "serviceInstitution": institution(
        "FD-20", "Which institution is providing the research support service for a fee?",
        condition=any_of(compare(IN_PROSPECTIVE + "roles/feeForService", "is not empty"),
                         answered(IN_PROSPECTIVE + "authorship", "author"))),
    "servicePerformer": yes_no(
        "FD-21", "Is that institution also the party that will perform the service?",
        condition=compare(IN_PROSPECTIVE + "serviceInstitution", "is not empty")),
    "transfer": yes_no(
        "FD-22", "Will human data or human materials be transferred between institutions as part of this "
        "clinical trial?", condition=PHARMA_RESOLVED),
    "transferToLead": yes_no(
        "FD-23", "Will data or materials collected from trial participants be sent from the participating "
        "institutions to the lead institution?", condition=answered(IN_PROSPECTIVE + "transfer", True)),
    "transferForAnalysis": yes_no(
        "FD-24", "Will materials be sent from the lead institution to one particular institution, so that it "
        "can carry out analysis for this study?", condition=answered(IN_PROSPECTIVE + "transferToLead", False)),
    "authorship": question(
        "FD-25", "Will the investigator at that institution be an author or a non-author contributor?",
        description="As the ICMJE recommendations on authorship define them.",
        options=[("author", "Author"), ("non-author", "Non-author contributor")],
        condition=answered(IN_PROSPECTIVE + "transferForAnalysis", True)),
}, condition=all_of(IN_SCOPE, answered(ENROLMENT, True)))

retrospective = section("Transfer of data and materials", {
    "transfer": yes_no(
        "FD-26", "Will human data or human materials be transferred between institutions for research that is "
        "not part of an active, prospective clinical trial?"),
    "collaboration": yes_no(
        "FD-27", "Is the transfer part of a collaboration between all of the parties involved?",
        condition=answered(IN_RETROSPECTIVE + "transfer", True)),
    "recipientStudy": yes_no(
        "FD-28", "Is the transfer being done so the recipient can carry out its own study?",
        condition=answered(IN_RETROSPECTIVE + "collaboration", False)),
    "feeForService": yes_no(
        "FD-29", "Is the transfer being done so the recipient can provide a service related to the data or "
        "materials, for a fee?", condition=answered(IN_RETROSPECTIVE + "recipientStudy", False)),
    "serviceRequester": institution(
        "FD-30", "Which institution is requesting the service?",
        condition=answered(IN_RETROSPECTIVE + "feeForService", True)),
}, condition=all_of(IN_SCOPE, answered(ENROLMENT, False)))

# Once the transfer questions are reached without an exit: a retrospective study, or a prospective one past its
# pharma questions
after_transfers = all_of(IN_SCOPE, any_of(answered(ENROLMENT, False), PHARMA_RESOLVED))

visiting = section("Visiting personnel", {
    "visitingPersonnel": yes_no(
        "FD-31", "Will anyone from one TAHSN institution be working at another TAHSN institution for this "
        "study?"),
    "healthRecords": yes_no(
        "FD-32", "Will they access electronic health records (EHR or EMR) at the institution they are visiting?",
        condition=answered("visiting/visitingPersonnel", True)),
}, condition=after_transfers)

funding = section("Funding", {
    "fundsTransferred": yes_no(
        "FD-33", "Will funds be transferred between participating institutions as part of this study?"),
    "fundingSource": question(
        "FD-34", "Where do the funds being transferred come from?",
        options=[("granting-agency", "A granting agency"),
                 ("pharmaceutical", "A pharmaceutical company"),
                 ("internal", "Internal institutional sources (such as foundation or research institute funds), "
                  "or unrestricted funds")],
        condition=answered("funding/fundsTransferred", True)),
    "cihr": yes_no(
        "FD-35", "Is the Canadian Institutes of Health Research (CIHR) the granting agency?",
        condition=answered("funding/fundingSource", "granting-agency")),
}, condition=after_transfers)

digital = section("Digital security", {
    "thirdPartySoftware": yes_no(
        "FD-36", "Will third-party software, digital tools or technology be installed or run inside the secure "
        "network (behind the firewall) of more than one participating institution?"),
}, condition=after_transfers)

# --- The protocol ----------------------------------------------------------------------------------------------

# Its label ends the sentences extraction tells the submitter, such as "The study protocol is missing, please upload
# it" and "Unable to identify the study protocol"
protocol = {
    "jcr:primaryType": "sch:DocumentRequirement",
    "label": "study protocol",
    "description": "The study protocol, or for non-clinical work the scope of work or the research plan, as a PDF "
    "or Word document.",
    "acceptedFileTypes": [
        "application/pdf",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/msword",
    ],
    "required": True,
}

# Asked as soon as the protocol is parsed, with the protocol structure IAP shares as reference. The front door's
# workflow waits for the verdict at a message event of the same name, and a sure no ends the request there.
is_protocol = {
    "jcr:primaryType": "sch:ValidationRequirement",
    "label": "Is this a study protocol?",
    "description": "Checked from the uploaded document.",
    "document": "protocol",
    "confidenceThreshold": 0.7,
    "templatePath": "/libs/iap/extractionTemplates/studyProtocol.md",
    "prompt": "Decide whether this document is a research study protocol, or for non-clinical work a scope of work "
    "or a research plan. Use the protocol structure reference given above these instructions as domain knowledge. "
    "A protocol describes a study that is planned or underway; its structure covers a substantial part of that "
    "reference: background or rationale, objectives, design or methods, participants or data sources, and usually "
    "safety, statistics, ethics or consent, references. Order and naming vary; a document does not need every "
    "section to qualify, and abbreviated protocols and protocol synopses count. Not protocols: informed-consent "
    "forms, blank questionnaires or surveys, budgets, contracts and agreements, CVs, ethics-board letters or "
    "approvals, administrative letters, operating manuals, and published papers. Judge what the document IS, not "
    "what it mentions: a consent form that refers to the study protocol is still a consent form. Do not guess: if "
    "you cannot tell safely, report that the answer was not found.",
}

schema = {
    "jcr:primaryType": "sch:Schema",
    "title": "Multi-centre agreement front door",
    "v1": {
        "jcr:primaryType": "sch:SchemaVersion",
        "version": "1.0",
        "tags": ["active"],
        "jcr:reference:workflow": "/Workflows/frontDoor/v1",
        "description": "The questions that decide whether a study across TAHSN institutions falls under the "
        "multi-centre agreement, and what its implementing letter needs.",
        "protocol": protocol,
        "is_protocol": is_protocol,
        FORM: {
            "jcr:primaryType": "sch:FormRequirement",
            "label": "Front door",
            "description": "Tell us about the study, so that it reaches the right reviews.",
            "documents": ["protocol"],
            "scope": scope,
            "leadSite": lead_site,
            "prospective": prospective,
            "retrospective": retrospective,
            "visiting": visiting,
            "funding": funding,
            "digital": digital,
        },
    },
}

# LF on every platform, as the repository keeps it
with open(sys.argv[1], "w", encoding="utf-8", newline="\n") as output:
    json.dump(schema, output, indent=2, ensure_ascii=False)
    output.write("\n")
