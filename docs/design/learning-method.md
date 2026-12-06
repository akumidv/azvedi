# Learning method

> **Superseded as current truth by [azvedi.md](azvedi.md).** Kept as research and rationale; where it disagrees with azvedi.md, azvedi.md wins.

Status: design proposal for the owner's approval. This document describes the method across learning goals.
[Initial design](initial-design.md) owns the article rubric, evidence rules, review and stamp workflow, and migration.
The consuming project supplies its subject, material language, sources, and learning priorities.

## Learning goals

Start with something the learner wants to be able to do. Express it as an observable outcome in a study unit.
The unit contains an explanation, a representative example, and a self-check with an expected answer. Name the
prerequisites and put the conditions that affect the answer where the learner will encounter them. The same unit
can serve several goals when it teaches the same outcome. The plan and the form of practice adapt to the goal.

| Goal | What the learner specifies | How to assess progress |
| --- | --- | --- |
| Personal study | A topic or ability, starting knowledge, priorities, and available time | Apply the explanation to a nearby case. Revisit outcomes that still need practice. |
| Exam | The syllabus or assessed competencies, deadline, and exam conventions | Solve a representative problem or construct an answer under the expected conditions. Check reasoning as well as the result. |
| Interview | The target role, expected depth, and available preparation time | Give a short spoken answer from memory, answer a follow-up that changes one assumption, and explain when the answer applies. |
| Entry into a field | The situations the learner wants to navigate and the decisions they expect to make | Distinguish two plausible cases, justify a next step, and identify what information could change it. |

The learner chooses target outcomes and supplies time constraints. The planner orders the prerequisite closure and
allocates time from explicit inputs. First study, revision, and goal-specific practice draw from the same available
hours. A deadline plan should show which outcomes fit and which are left uncovered when time runs short. The
reader records study progress separately from the document's verification status. A learner who has read a unit
can use its self-check to decide whether the outcome needs more practice.

## Grounding a draft in evidence

Give the author one bounded brief with the outcome, audience, scope, relevant prerequisites, evidence locators or
excerpts, and the conditions that must survive into the example and self-check. For an update, start from the
accepted revision and identify the passages and claims affected. A fresh work context built from these materials
keeps the task anchored when a long conversation contains superseded decisions or conflicting conventions.

An LLM can propose an explanation, example, or likely source from memory. Before using it as support, open the
source and record the edition, version, section, or other locator the reviewer can inspect. Preserve the passages
that establish scope and exceptions alongside any excerpt. Where evidence conflicts, record the competing
conventions and identify the one the study unit uses. Mark unresolved key claims in the draft so uncertainty
survives later editing. A brief or claim locator can be reused across sessions while its source stays inspectable.

Support depends on the claim. A historical source can establish what its author recorded. A derivation can
establish a result from checked premises. A scoped observation can establish what happened under documented
conditions. A synthetic example can teach how a rule works and should be identified when the example could be
mistaken for an observation. A citation, quote, or successful rerun gives the reviewer something to inspect. The
reviewer checks whether that evidence supports the teaching claim in its stated scope.

## Proportional independent review

Start with mechanical checks and one independent review. Give the reviewer the exact draft or diff, the learning
outcome, and access to the evidence. The reviewer works in a fresh context, reaches their own verdict, and records
the checked claims, source locations, scope and open findings. Follow the independence requirements in the
[initial design](initial-design.md#prepare-check-stamp). The reviewer attempts the self-check before reading the
provided answer and checks how the article handles the conditions that change it.

Review a new unit against its full outcome. For an update with an accepted base, check the changed claims and
affected examples, answers, and conclusions. Reuse evidence for unchanged claims when its scope and version still
apply. Expand to a full review when the base or the extent of the change is unclear. A specialist or second pass
can resolve an identified problem such as a contested interpretation, a derivation that cannot be checked in the
first pass, or conflicting evidence. Open findings on claims needed for the outcome keep the unit in draft.

## Cost through acceptance

Use an economical author for a bounded brief and scripts for repeatable work. Preserve enough context for the
author to carry through decisive conditions and for the reviewer to inspect the original evidence. A narrow context
that drops a condition can shift time and tokens into review, source retrieval, and rewriting. Escalate a named
difficult decision when additional effort is justified by that decision.

Compare workflows from the brief to the accepted revision. Record input, cached input, and output tokens by role,
including evidence preparation, authoring, independent review, specialist escalation, and fix verification where
they incur model use. Record wall-clock effort, owner time, and available monetary cost, including retries and
units that remain blocked or are rejected. Include illustration generation and visual review. Reuse versioned
source excerpts and durable briefs across units where their scope applies. Use scripts to find changed files,
resolve references and identify unchanged evidence before sending context to a model. Give the reviewer the
locators to retrieve surrounding context on demand. Set an effort budget for each task and surface unresolved
claims when it is exhausted. A budget can change the scope of a unit or trigger escalation. Acceptance still
depends on the same evidence and outcome criteria. Compare economical and stronger drafting on the same brief and compare
one versus two reviews on the same frozen material, with a shared acceptance rubric. A promising workflow keeps
the decisive conditions and reduces total effort across comparable cases. The baseline pilot in the
[initial design](initial-design.md#implementation-sequence) describes how to collect this evidence.

## Illustrations

Specify what the learner should notice, compare or infer before picking a format. A worked example can make
reasoning visible. A timeline can distinguish sequence from cause. A comparison table can show a decisive
contrast. An annotated excerpt, image or map can teach close reading. A diagram can expose a relationship that
prose leaves implicit. An interactive chart earns its cost when changing an input teaches something a static
example cannot show as clearly.

Start with the simplest format that supports the outcome. Reuse a suitable source asset when its provenance
and usage terms are known. Use deterministic rendering for precise labels, dates, relationships and data.
A model can propose a storyboard, a fictional scene or a draft image. Give it the intended takeaway and
constraints. Keep factual labels editable where practical and record whether the illustration is sourced,
reconstructed, schematic or fictional. A generated image can illustrate an interpretation. Historical,
observational and quantitative claims require evidence independent of the generated asset.

Review the rendered illustration with the article. Check labels, ordering, scale, omissions and any implication
the learner might draw. Verify sourced details against the underlying evidence and use a caption or text
alternative to convey the takeaway and relevant limits. A visual that carries a key claim belongs to the
reviewed scope with its provenance and inputs. Optional decorative material should remain clearly outside that
scope. The consuming project owns the assets. The method works with prose, tables and images without a
chart generator or a required visual generation service.

### Example from a descriptive subject

An introductory local-history unit could teach the learner to distinguish an approved proposal from an enacted
decision using a fictional archive. One illustrative council minute records approval of a draft. A later minute
records a final vote, and an accompanying register gives the date the decision took effect. An annotated
timeline can show the three separate events and link each to the fictional excerpt that supports it. The explanation
identifies what each document establishes in this example and the limits of drawing the same inference from a
different archive with different procedures.

The self-check replaces the final minute with another draft and asks what the learner can establish. A good answer
identifies the approval of the draft and leaves final adoption and its effective date unresolved. In a unit about
a real archive, the rule linking a recorded event to legal or practical effect would need evidence for the relevant
place, time, and procedure. The reviewer would check the wording and locators of the records, any applicable
procedure, and whether the expected answer stays within what those sources establish.

## Indicators

| Question | Indicator |
| --- | --- |
| Can the learner perform the outcome? | A first attempt at an unseen variant, followed by a later attempt when recall matters. Record the condition or reasoning step missed. |
| Can the reviewer establish what was taught? | Key claims with locatable, scope-matched support and unresolved material findings. Check full rubric coverage when assessing this indicator. |
| Does review find consequential problems? | Missed or corrected conditions, incorrect worked answers, and claims that overreach the evidence, grouped by comparable task. |
| Is the workflow economical? | Total cost and effort through acceptance, with blocked cases and review-driven rework visible. |
| Does the plan help the learner prepare? | Outcomes practised successfully within the available hours, overdue revision, and explicitly uncovered outcomes at the deadline. |

The indicators answer different questions. A successful review supports trust in the material. A successful
self-check supplies evidence about the learner. Measurements on a few contrasting units can guide method changes
for those task types. Wider claims about learning gains or cost savings require broader observations.
