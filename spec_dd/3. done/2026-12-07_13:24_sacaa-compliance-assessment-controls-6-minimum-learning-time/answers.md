# Answers: sacaa-compliance-assessment-controls-6-minimum-learning-time

Asked by `/sdd:start` before the spec was written.

- Q: Should time a learner spends on a quiz/form page count toward any minimum? → A: No, topics only: only `TopicProgress` accumulates time, so a quiz attempt never fills its own prerequisite (asked up front)
- Q: When a learner tests out of a section (`learner-interface-features-2-test-out`), do the topic and course part minimums in that section still apply? → A: Test-out waives them; the quiz-level course minimum counts only time actually spent (asked up front)
- Q: A course part sets a minimum but its last item is a quiz form. Where is the part minimum enforced? → A: Gate the form start: `_form_start_gate` refuses to start that form until the part's active time is met (asked up front)
- Q: For an estimated minimum, should authors be able to set a fraction of the estimate? → A: No factor: the switch gives the full estimate; authors wanting less give an explicit time (asked up front)
- Q: A topic with a minimum but no presence rule sends no activity signal. How does it get one? → A: Run the detector and ping there too, with no warning dialog or exit unless a presence rule is also set (asked after research)
- Q: What is the most one gap between interaction stamps can credit? → A: min(gap, cap), where cap is the page's presence timeout when set, otherwise 150 s (asked after research)
- Q: Is a course part minimum one total across the part or a default cascaded to each topic? → A: One part total, checked at the last item; each topic's own minimum is separate (asked after research)
- Q: Which topic pages record learning time? → A: Every topic page of a course that sets a minimum anywhere (topic, part or quiz form); other courses send no pings (asked after research)
