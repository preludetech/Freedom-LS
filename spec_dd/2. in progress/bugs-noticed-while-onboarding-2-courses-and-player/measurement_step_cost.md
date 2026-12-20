# Measurement: the cost of one player step

Taken 2026-12-20 on this branch, before any change, with a throwaway pytest (deleted afterwards).
Each course is N parts of M topics. The learner is registered and has visited item 1 once; the
measured request is a boosted `GET /courses/<slug>/1/` (`HX-Request` and `HX-Boosted` set), best of
three, in the Django test client on a developer laptop. Times are server-side only.

| items | server time | response size | outline share of the response |
| --- | --- | --- | --- |
| 5 | 161 ms | 49 KB | 13 KB |
| 50 | 234 ms | 132 KB | 95 KB |
| 300 | 430–485 ms | 568 KB | 531 KB |
| 1000 | 919 ms | 1.7 MB | 1.68 MB |

The outline costs about 1.7 KB of HTML per item. The content column and the rest of the chrome are
about 36 KB whatever the course size.

Profile of the 300-item step (cProfile, 0.92 s under the profiler):

| function | cumulative |
| --- | --- |
| `render` of the whole page (`view_topic` → `shortcuts.render`) | 0.34 s, of which cotton components 0.10 s |
| `_player_chrome_context` (`views.py:2555`) | 0.18 s |
| `_player_course_index` → `get_course_index` (`views.py:1960`, `utils.py:583`) | 0.13 s |
| `_course_access_decision` (`views.py:1572`) | 0.06 s |
| `_fetch_player_progress_maps` | 0.02 s |

## What it shows

- Database queries do not grow with the outline. `test_player_page_query_count_does_not_grow_with_items`
  already holds that.
- The time that grows is Python: rendering the outline template, then building the outline data
  and chrome context. Most of the bytes are the outline too.
- The browser then parses the whole page, keeps `#interface-main` and `#course-toc-region`, and
  replaces the outline's DOM. That part was not measured; at 300 items it is half a megabyte of
  HTML to parse and a few thousand nodes to rebuild, plus every `coursePart` Alpine component
  re-initialising.
- A mark-complete step is two such requests: the POST runs the item pipeline before it redirects,
  then the GET of the next item builds everything again.

status: ok
