"""Reader routes for the learning section (T-001 spike; packet TASK-004
adds the pages below the two roots, the bare-root redirects and the
missing-address catch-all).

The reader routes own the no-slash forms under the two roots (F-015,
owner-approved): the bare roots /learn/sw and /learn/en answer a
permanent redirect to the slash roots, and every other no-slash address
under either root falls through to the catch-all and answers the one
missing-address page of its language, with no redirect. Addresses
outside the two roots stay as they are.
"""
from django.urls import path

from apps.content import views

urlpatterns = [
    path("sw/", views.root, {"lang": "sw"}, name="content-reader-sw"),
    path("en/", views.root, {"lang": "en"}, name="content-reader-en"),
    path("sw", views.root_redirect, {"lang": "sw"}, name="content-reader-sw-bare"),
    path("en", views.root_redirect, {"lang": "en"}, name="content-reader-en-bare"),
    path("sw/blog/", views.list_page, {"lang": "sw", "placement": "blog"}, name="content-reader-sw-blog"),
    path("sw/blog/<int:page>/", views.list_page, {"lang": "sw", "placement": "blog"},
         name="content-reader-sw-blog-page"),
    path("sw/academy/", views.list_page, {"lang": "sw", "placement": "academy"},
         name="content-reader-sw-academy"),
    path("sw/academy/<int:page>/", views.list_page, {"lang": "sw", "placement": "academy"},
         name="content-reader-sw-academy-page"),
    path("sw/blog/<uuid:item_id>/", views.item_page, {"lang": "sw", "placement": "blog"},
         name="content-reader-sw-blog-item"),
    path("sw/academy/<uuid:item_id>/", views.item_page, {"lang": "sw", "placement": "academy"},
         name="content-reader-sw-academy-item"),
    path("sw/privacy/", views.privacy, {"lang": "sw"}, name="content-reader-sw-privacy"),
    path("en/blog/", views.list_page, {"lang": "en", "placement": "blog"}, name="content-reader-en-blog"),
    path("en/blog/<int:page>/", views.list_page, {"lang": "en", "placement": "blog"},
         name="content-reader-en-blog-page"),
    path("en/academy/", views.list_page, {"lang": "en", "placement": "academy"},
         name="content-reader-en-academy"),
    path("en/academy/<int:page>/", views.list_page, {"lang": "en", "placement": "academy"},
         name="content-reader-en-academy-page"),
    path("en/blog/<uuid:item_id>/", views.item_page, {"lang": "en", "placement": "blog"},
         name="content-reader-en-blog-item"),
    path("en/academy/<uuid:item_id>/", views.item_page, {"lang": "en", "placement": "academy"},
         name="content-reader-en-academy-item"),
    path("en/privacy/", views.privacy, {"lang": "en"}, name="content-reader-en-privacy"),
    # The catch-alls stay last: every other address under either root,
    # slash or no slash, answers the missing-address page.
    path("sw/<path:rest>", views.missing, {"lang": "sw"}, name="content-reader-sw-missing"),
    path("en/<path:rest>", views.missing, {"lang": "en"}, name="content-reader-en-missing"),
]
