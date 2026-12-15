from django.urls import path, re_path
from django.views.generic.base import RedirectView

# Redirect select original Share section URLs to the current ones.
# (Omit accounts, API, later parts of multi-step sequences, etc.)

urlpatterns = [
    # Share section main page
    path('', RedirectView.as_view(pattern_name='ps-main')),

    # Terms of Agreement
    path('terms-of-agreement/', RedirectView.as_view(
        pattern_name='ps-terms-of-agreement')),

    # Post a (new) Sighting form
    path('sightings/new/', RedirectView.as_view(
        pattern_name='ps-new-sighting')),

    # Sightings Locator
    path('sightings/locator/', RedirectView.as_view(
        pattern_name='ps-sightings-locator')),

    # Manage Your Sightings
    path('sightings/manage/', RedirectView.as_view(
        pattern_name='ps-manage-sightings')),
    path('sightings/<int:sighting_id>/', RedirectView.as_view(
        pattern_name='ps-sighting')),

    # Recent Sightings, and sightings by year
    path('sightings/', RedirectView.as_view(
        pattern_name='ps-sightings')),
    re_path(r'^sightings/year-(?P<year>[0-9]{4})/$',
        RedirectView.as_view(pattern_name='ps-sightings-by-year')),

    # Ask the Botanist
    path('questions/', RedirectView.as_view(pattern_name='ps-questions')),
    re_path(r'^questions/all/(?P<year>[0-9]{4})/q(?P<question_id>[0-9]{1,})/$',
        RedirectView.as_view(pattern_name='ps-question-and-answer')),
    re_path(r'^questions/all/(?P<year>[0-9]{4})/$',
        RedirectView.as_view(pattern_name='ps-all-questions-by-year')),
    path('questions/all/', RedirectView.as_view(
        pattern_name='ps-all-questions')),

    # Checklists
    path('checklists/', RedirectView.as_view(pattern_name='ps-checklists')),
    path('checklists/<int:checklist_id>/', RedirectView.as_view(
        pattern_name='ps-checklist')),

    # Find People
    path('people/', RedirectView.as_view(pattern_name='ps-find-people')),

    # Your Profile page
    path('profile/', RedirectView.as_view(pattern_name='ps-your-profile')),

    # Staff-Only area urls
    path('staff/images', RedirectView.as_view(
        pattern_name='ps-screen-images')),
]