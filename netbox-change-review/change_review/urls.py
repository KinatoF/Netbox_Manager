from django.urls import include, path

from utilities.urls import get_model_urls

from . import views  # noqa: F401

app_name = 'change_review'
urlpatterns = [

    path('policies/', include(get_model_urls('change_review', 'reviewpolicy', detail=False))),
    path('policies/<int:pk>/', include(get_model_urls('change_review', 'reviewpolicy'))),

    path('rules/', include(get_model_urls('change_review', 'reviewpolicyrule', detail=False))),
    path('rules/<int:pk>/', include(get_model_urls('change_review', 'reviewpolicyrule'))),

    path('change-requests/', include(get_model_urls('change_review', 'changerequest', detail=False))),
    path('change-requests/<int:pk>/', include(get_model_urls('change_review', 'changerequest'))),

    path('reviews/', include(get_model_urls('change_review', 'changerequestreview', detail=False))),
    path('reviews/<int:pk>/', include(get_model_urls('change_review', 'changerequestreview'))),

]
