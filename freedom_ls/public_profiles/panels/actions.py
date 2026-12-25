"""The actions of the public profile section, each saving part of the signed-in
user's own profile."""

from panel_framework.actions import INLINE_FORM_TEMPLATE, EditAction

from freedom_ls.public_profiles.forms import AboutForm
from freedom_ls.public_profiles.models import PublicProfile

ABOUT_CHANGED = "publicProfileAboutChanged"

# A name the section config grants on the user's own row. It is not a Django
# permission: a learner holds none of those on their own profile.
CHANGE_OWN_PUBLIC_PROFILE = "change_own_public_profile"


class EditAboutAction(EditAction):
    label = "Edit about"
    action_name = "edit_about"
    # Named explicitly: EditAction falls back to the model's change permission.
    capability = CHANGE_OWN_PUBLIC_PROFILE
    renders_in_footer = False
    autofocus_first_field = False
    template_name = INLINE_FORM_TEMPLATE
    inline_form_id = "public-profile-about-form"
    success_message = "About saved."

    def __init__(self, profile: PublicProfile) -> None:
        super().__init__(
            form_class=AboutForm,
            form_title="About",
            instance=profile,
            success_events=(ABOUT_CHANGED,),
        )
