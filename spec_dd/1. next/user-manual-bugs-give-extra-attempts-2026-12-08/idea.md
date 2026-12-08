# Learner search misses a typed full name

Found while documenting the give-extra-attempts manual flow.

## Bug: searching a learner's full name finds nothing

On the educator **Learners** page, **Search** matches a learner's first name, last name and email
each on its own. Typing a full name, such as "Sam Extra", matches none of them, so the table shows
**No results** although the learner exists. Staff naturally type the name they see in the table.

- **Observed:** searching "Sam Extra" shows "No results". Searching "Sam", "Extra" or
  "extra-spent" finds the learner.
- **Expected:** searching "Sam Extra" finds Sam Extra.
- **Seen as:** Educator with the Organisation admin role (demodev@email.com), after
  `uv run python manage.py qa_create_extra_attempts_scenario`.

Reproduction:

1. Sign in as an educator and open **Educator Interface**, then **Learners**.
2. Type "Sam Extra" in **Search**.
3. The table shows **No results**.

The learner table's search is declared on `search_fields` in
`freedom_ls/educator_interface/panels/learner/data_tables.py`. Other educator tables that search
people by name may behave the same way.
