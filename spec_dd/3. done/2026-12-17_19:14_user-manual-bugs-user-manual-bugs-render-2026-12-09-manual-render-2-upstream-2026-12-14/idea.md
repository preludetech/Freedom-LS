# The retire-content walkthrough seed retires nothing and leaves placeholder data on screen

Three bugs met while refreshing the user manual's `retire-content` flow. All three are in its seed
data, not in the product.

## 1. The seed retires nothing

### Observed

`qa_create_retire_walkthrough_scenario` creates the cohort and its learners but retires no
content. The **How to spot retired content** page only has Retired badges to show because earlier
runs left retired content in the database. On a fresh database there is nothing retired to
capture.

The seed also leaves placeholder names on screen: the cohort "QA Retire Cohort", learners
"Cohort 1" and "Cohort 2", and two leftover members "Retire A" and "Retire B" (from
`qa_create_retired_content_scenario`) in the same cohort.

### Expected

The flow's seed, run on its own, leaves a retired course, a retired topic and a retired quiz
question that learners did some work on before it was retired. It also leaves cohort and learner
names that suit the manual.

## 2. Learner emails in the captures are placeholders

### Observed

On the **Learners** page and under the learner's name on their page, the captures show
`qa-cohort-1@example.com`. The persona map has no line for these accounts, so the after seed
leaves them unchanged.

### Expected

The learners on screen have the example-data emails the manual's page standard asks for.

## 3. The flow's data is not in the Your Brand organisation

### Observed

The sidebar's organisation switcher reads "DemoDev" with a "D" initials tile in steps 5 and
5-phone of **How to spot retired content**. The flow's cohort sits in the demodev organisation.

### Expected

The flow's data sits in the Your Brand example organisation with its logo, as the user-docs
config's `Example organisation` says.

## Why it matters

The manual's retired-content pages can't be rebuilt from a clean database, and its captures show
test placeholders and the wrong organisation.

## Reproduce

1. On a fresh development database, run `uv run python manage.py qa_create_retire_walkthrough_scenario`,
   then `uv run python manage.py qa_apply_persona_map .claude/user-docs/personas.md`.
2. Sign in as the QA admin and open the educator interface.
3. Open **Cohorts**, then the walkthrough's cohort, then **Report**. No Retired badge shows, the
   names are placeholders, and the organisation switcher reads DemoDev.
