from django.conf import settings
from django.conf.urls.static import static
from django.urls import include, path

from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('filme/<uuid:movie_uid>/', views.movie_detail, name='movie_detail'),
    path('filme/<uuid:movie_uid>/avaliar/', views.rate_movie, name='rate_movie'),
    path('search/', views.search_movies, name='search_movies'),
    path('cart/', views.cart, name='cart'),
    path('cart/cupom/', views.apply_coupon, name='apply_coupon'),
    path('add_cart/<uuid:movie_uid>/', views.add_cart, name='add-cart'),
    path('add_cart/<uuid:movie_uid>', views.add_cart, name='add-cart-noslash'),
    path(
        'cart/item/<uuid:cart_item_uid>/atualizar/',
        views.update_cart_item,
        name='update_cart_item',
    ),
    path(
        'remove_cart_item/<uuid:cart_item_uid>/',
        views.remove_cart_item,
        name='remove_cart',
    ),
    path(
        'remove_cart_item/<uuid:cart_item_uid>',
        views.remove_cart_item,
        name='remove_cart_noslash',
    ),
    path('escolha_acento/', views.escolha_acento, name='escolha_acento'),
    path('pagamento/', views.payment, name='payment'),
    path('pagamento/sucesso/', views.payment_success, name='payment_success'),
    path('pag_fim/', views.pag_fim, name='pag_fim'),
    path('ingresso/<str:order_code>/', views.order_ticket, name='order_ticket'),
    path('login/', views.login_page, name='login'),
    path('register/', views.register_page, name='register'),
    path('logout/', views.logout_view, name='logout'),
    path('usuario/', views.usuario, name='usuario'),
    # API REST v1 + OpenAPI 3.1
    path('api/', include('home.api.urls')),
    # Portaria e Painel Administrativo (restrito a staff)
    path('validar-ingresso/', views.validar_ingresso, name='validar_ingresso'),
    path(
        'validar-ingresso/<str:token>/',
        views.validar_ingresso,
        name='validar_ingresso_token',
    ),
    path('pagina_adm/', views.pagina_adm, name='pagina_adm'),
    path('pagina_adm/sessoes/', views.gerenciar_sessoes, name='gerenciar_sessoes'),
    path(
        'pagina_adm/sessoes/<uuid:session_uid>/remover/',
        views.remover_sessao,
        name='remover_sessao',
    ),
    path('pagina_adm/auditoria/', views.auditoria_adm, name='auditoria_adm'),
    path('cadastro-filme/', views.add_movie, name='cadastro_filme'),
    path('editar_filme/', views.editar_filme, name='editar_filme'),
    path('editar_filme/<uuid:movie_uid>/', views.editar_filme, name='editar_filme'),
    path('remover_filme/', views.remover_filme, name='remover_filme'),
    path('delete_movie_by_name/', views.delete_movie_by_name, name='delete_movie_by_name'),
    path('adicionar-genero/', views.adicionar_genero, name='adicionar_genero'),
    path('remover-genero/', views.remover_genero, name='remover_genero'),
    path('adicionar_comida/', views.adicionar_comida, name='adicionar_comida'),
    path('remover_comida/', views.remover_comida, name='remover_comida'),
    path('lista_filmes/', views.lista_filmes, name='lista_filmes'),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
