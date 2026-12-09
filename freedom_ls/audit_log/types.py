from dataclasses import dataclass

type JSONValue = (
    str | int | float | bool | None | list[JSONValue] | dict[str, JSONValue]
)


@dataclass
class PersonSubject:
    """A person an entry names besides its target, as a screen shows them.

    `name` is the live display name, or the words for a person who no
    longer exists. `user_pk` picks the avatar colour and is None once the
    person is gone, which is how a screen tells a deleted person apart.
    `url` is the learner page, set only when the viewer may open it.
    """

    name: str
    user_pk: int | None
    picture_url: str | None = None
    url: str | None = None
