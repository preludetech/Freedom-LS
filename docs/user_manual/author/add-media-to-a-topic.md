---
flow: add-media-to-a-topic
audience: author
url_paths: []
source_files:
  - config/settings_base.py
  - freedom_ls/content_engine/templates/cotton/youtube.html
  - freedom_ls/content_engine/templates/cotton/picture.html
  - freedom_ls/content_engine/templates/cotton/pdf-embed.html
  - freedom_ls/content_engine/templates/cotton/audio.html
  - freedom_ls/content_engine/templates/cotton/audio-clip.html
  - freedom_ls/content_engine/static/content_engine/js/alpine-components.js
  - freedom_ls/content_engine/templatetags/content_tags.py
  - freedom_ls/content_engine/validate.py
  - freedom_ls/content_engine/management/commands/content_save.py
  - claude_plugins/fls-content/skills/widget-reference/resources/c-youtube.md
  - claude_plugins/fls-content/skills/widget-reference/resources/c-picture.md
  - claude_plugins/fls-content/skills/widget-reference/resources/c-pdf-embed.md
  - claude_plugins/fls-content/skills/widget-reference/resources/c-audio.md
  - claude_plugins/fls-content/skills/widget-reference/resources/c-audio-clip.md
  - demo_content/functionality_demo_content_widgets/2. media/content.md
  - demo_content/functionality_demo_end_with_topic/1. topic/content.md
captured: 7b0ac4246
---

# How to add media to a topic

Put a video, a picture, a PDF or a recording in a topic, and give a longer recording a written
transcript.

## Who this is for

Course author.

## Settings

Each kind of media is a widget you write into the topic, where you want it to appear. A widget's
settings go inside its opening tag, such as
`<c-youtube video_id="01MXBvMeFCw" caption="A short description."></c-youtube>`.

| Name | Type | Description | Required | Examples |
| --- | --- | --- | --- | --- |
| `c-youtube` | Widget | A YouTube video, played in the page | No | See [A YouTube video](#a-youtube-video) |
| `c-picture` | Widget | A picture, with an **Expand** button that opens it full screen | No | See [A picture](#a-picture) |
| `c-pdf-embed` | Widget | A PDF, shown in a viewer in the page | No | See [A PDF](#a-pdf) |
| `c-audio` | Widget | A short recording, such as one word, played from a button on a card | No | See [A short recording](#a-short-recording) |
| `c-audio-clip` | Widget | A longer recording, with a seek bar and an optional transcript | No | See [A longer recording with a transcript](#a-longer-recording-with-a-transcript) |

A picture, PDF or recording is a file you keep with the course's other files. Its `src` setting
is the file's path from the topic, such as `images/landscape.svg` or `../images/landscape.svg`.
[About loading course content](../reference/about-loading-course-content.md) says how the files
reach the learning system.

## A YouTube video

| Name | Type | Description | Required | Examples |
| --- | --- | --- | --- | --- |
| `video_id` | Text | The video's id: the part after `v=` in its YouTube address | Yes | `01MXBvMeFCw` |
| `caption` | Text | A line shown under the player. Left out, there is none | No | `A short, descriptive caption.` |
| `video_title` | Text | The player's name for screen readers. Left out, it is `YouTube video player` | No | `Forklift pre-use check` |

## A picture

| Name | Type | Description | Required | Examples |
| --- | --- | --- | --- | --- |
| `src` | Text | The picture's path | Yes | `../images/landscape.svg` |
| `alt` | Text | What the picture shows, read aloud to people who can't see it. Use `""` for a picture that is only decoration | Yes | `A blue sky over a dark horizon` |
| `title` | Text | A visible line under the picture, and the heading when it opens full screen. Left out, there is none | No | `How a request flows` |
| `description` | Text | A longer caption under the title, shown in the page and full screen. Left out, there is none | No | `This longer description sits below the title.` |
| `number` | Text | Puts **Figure** and this number before the title. Left out, there is no number | No | `1` |

Every picture has an **Expand** button. You don't switch it on.

## A PDF

| Name | Type | Description | Required | Examples |
| --- | --- | --- | --- | --- |
| `src` | Text | The PDF's path | Yes | `sample.pdf` |
| `caption` | Text | A line shown under the viewer, and the viewer's name for screen readers. Left out, there is no line | No | `Sample PDF Document` |
| `height` | Text | The viewer's height. Left out, it is `600px` | No | `800px` |

## A short recording

| Name | Type | Description | Required | Examples |
| --- | --- | --- | --- | --- |
| `src` | Text | The recording's path | Yes | `audio/bravo.mp3` |
| `label` | Text | The word shown in bold on the card, also the play button's name | Yes | `Bravo` |
| `respelling` | Text | How to say the word, shown under it. Write the stressed syllable in capitals to show it in bold | No | `BRAH-voh` |
| `symbol` | Text | Short text in a tile at the left of the card | No | `B` |

## A longer recording with a transcript

| Name | Type | Description | Required | Examples |
| --- | --- | --- | --- | --- |
| `src` | Text | The recording's path | Yes | `audio/gettysburg.mp3` |
| `title` | Text | The recording's name, shown in bold above the seek bar | Yes | `The Gettysburg Address` |
| `kind` | Text | A short label at the right of the title. Left out, there is none | No | `Listening exercise` |

The transcript is the text you write between the opening and closing tags. Separate its
paragraphs with blank lines:

```markdown
<c-audio-clip src="audio/gettysburg.mp3" title="The Gettysburg Address" kind="Listening exercise">

Four score and seven years ago our fathers brought forth upon this continent, a new nation.

</c-audio-clip>
```

With text between the tags, the learner sees **Show transcript** under the player. With nothing
between them, there is no transcript and no toggle.

## What is checked

| Name | Accepted values |
| --- | --- |
| A picture's `src` | A file in the course. Use a `.jpg`, `.jpeg`, `.png`, `.gif`, `.bmp`, `.svg` or `.webp` file |
| A recording's `src` | A file in the course ending in `.mp3`, `.wav`, `.ogg`, `.m4a`, `.flac` or `.aac`. A constant-bitrate `.mp3` shows its length best |
| A PDF's `src` | A file in the course. Use a `.pdf` file |
| `label`, `title` on a recording | Text that isn't empty |

A setting that isn't on a widget's list above is dropped. When a picture, PDF or recording can't
be found, or a recording has no `label` or `title`, the learner sees a red box naming the file in
place of the widget.

## What learners see

The pictures below show the demo courses as Maria Santos, a learner, sees them.

A YouTube video plays inside the page, with the caption under it.

![A YouTube player in the page, with a caption under it.](../images/author-add-media-to-a-topic-01.png)

*As Maria Santos (learner): a YouTube video with a caption.*

A picture shows its number, title and description. **Expand** opens it full screen, with the
title above and the description below. Escape or the close button returns to the topic.

![A picture labelled Figure 1 with its title and description, and the Expand button outlined.](../images/author-add-media-to-a-topic-02.png)

*As Maria Santos (learner): a numbered picture with a title and a description.*

![The same picture full screen, with Figure 1 and the title at the top and the description at the bottom.](../images/author-add-media-to-a-topic-03.png)

*As Maria Santos (learner): the picture after Expand.*

A short recording is a card with the word, its respelling and a play button. Nothing loads until
the learner presses play, and pressing another play button stops the first.

![Four cards for Bravo, Charlie, Oscar and Romeo, each with a letter tile, a respelling and a play button. The Bravo play button is outlined.](../images/author-add-media-to-a-topic-04.png)

*As Maria Santos (learner): short recordings lined up in two columns.*

A longer recording has a play button, a seek bar and its length. With a transcript, **Show
transcript** sits under the seek bar.

![The Gettysburg Address player, labelled Listening exercise, with 0:00 / 2:13 and the Show transcript button outlined.](../images/author-add-media-to-a-topic-05.png)

*As Maria Santos (learner): a longer recording with a transcript, before it is opened.*

Selecting **Show transcript** opens the text under the player, and the button changes to **Hide
transcript**. The learner can read it before, during or after listening.

![The same player with the transcript open under it and the button reading Hide transcript.](../images/author-add-media-to-a-topic-06.png)

*As Maria Santos (learner): the transcript, opened.*

A PDF shows in a viewer inside the page, with the caption under it. The learner scrolls through
its pages in the viewer.

![A two-page PDF in a viewer in the page, with the caption Sample PDF Document under it.](../images/author-add-media-to-a-topic-07.png)

*As Maria Santos (learner): a PDF in its viewer. The viewer's buttons come from the learner's browser.*

## Result

Each widget shows where you wrote it in the topic, once the course content is loaded.

## Related pages

- [About loading course content](../reference/about-loading-course-content.md)
- [How to retire course content](retire-course-content.md)
- [How to continue a course](../learner/continue-a-course.md)
- [Course author pages](index.md)
