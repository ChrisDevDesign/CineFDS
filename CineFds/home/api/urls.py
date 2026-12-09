from django.urls import path

from . import views

urlpatterns = [
    path('v1/filmes/', views.api_movies, name='api_movies'),
    path(
        'v1/sessoes/<uuid:session_uid>/assentos/',
        views.api_session_seats,
        name='api_session_seats',
    ),
    path(
        'v1/sessoes/<uuid:session_uid>/holds/',
        views.api_session_holds,
        name='api_session_holds',
    ),
    path('v1/reservas/', views.api_orders, name='api_orders'),
    path('v1/openapi.json', views.api_openapi_schema, name='api_openapi_schema'),
    path('docs/', views.api_docs_view, name='api_docs'),
]
