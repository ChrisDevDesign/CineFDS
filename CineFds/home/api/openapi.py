def build_openapi_schema(request=None):
    server_url = request.build_absolute_uri('/').rstrip('/') if request else 'http://127.0.0.1:8000'
    return {
        'openapi': '3.1.0',
        'info': {
            'title': 'CineFDS API',
            'version': '1.0.0',
            'description': (
                'API REST do CineFDS para consulta de programação, disponibilidade '
                'de poltronas ao vivo, reserva temporária (TTL) e histórico de reservas.'
            ),
        },
        'servers': [{'url': server_url}],
        'components': {
            'securitySchemes': {
                'sessionCookie': {
                    'type': 'apiKey',
                    'in': 'cookie',
                    'name': 'sessionid',
                },
                'csrfHeader': {
                    'type': 'apiKey',
                    'in': 'header',
                    'name': 'X-CSRFToken',
                },
            },
            'schemas': {
                'ErrorResponse': {
                    'type': 'object',
                    'properties': {
                        'error': {
                            'type': 'object',
                            'properties': {
                                'code': {'type': 'string'},
                                'message': {'type': 'string'},
                                'status': {'type': 'integer'},
                                'details': {'type': 'object'},
                            },
                            'required': ['code', 'message', 'status'],
                        }
                    },
                    'required': ['error'],
                },
                'HoldCreateRequest': {
                    'type': 'object',
                    'properties': {
                        'seats': {
                            'type': 'array',
                            'items': {'type': 'string', 'example': 'E6'},
                            'minItems': 1,
                            'maxItems': 10,
                        },
                        'replace_existing': {'type': 'boolean', 'default': True},
                    },
                    'required': ['seats'],
                },
            },
        },
        'paths': {
            '/api/v1/filmes/': {
                'get': {
                    'summary': 'Lista filmes em cartaz com sessões ativas',
                    'parameters': [
                        {'name': 'q', 'in': 'query', 'schema': {'type': 'string'}},
                        {'name': 'categoria', 'in': 'query', 'schema': {'type': 'string'}},
                        {'name': 'data', 'in': 'query', 'schema': {'type': 'string', 'format': 'date'}},
                        {'name': 'ordering', 'in': 'query', 'schema': {'type': 'string'}},
                        {'name': 'page', 'in': 'query', 'schema': {'type': 'integer', 'minimum': 1}},
                        {'name': 'page_size', 'in': 'query', 'schema': {'type': 'integer', 'minimum': 1, 'maximum': 50}},
                    ],
                    'responses': {
                        '200': {'description': 'Lista paginada de filmes'},
                        '400': {'description': 'Parâmetro de filtro inválido'},
                    },
                }
            },
            '/api/v1/sessoes/{session_uid}/assentos/': {
                'get': {
                    'summary': 'Retorna o mapa de poltronas ao vivo da sessão',
                    'parameters': [
                        {
                            'name': 'session_uid',
                            'in': 'path',
                            'required': True,
                            'schema': {'type': 'string', 'format': 'uuid'},
                        }
                    ],
                    'responses': {
                        '200': {'description': 'Mapa de assentos e resumo de disponibilidade'},
                        '404': {'description': 'Sessão não encontrada'},
                    },
                }
            },
            '/api/v1/sessoes/{session_uid}/holds/': {
                'post': {
                    'summary': 'Cria ou renova reserva temporária (TTL) de poltronas',
                    'security': [{'sessionCookie': [], 'csrfHeader': []}],
                    'parameters': [
                        {
                            'name': 'session_uid',
                            'in': 'path',
                            'required': True,
                            'schema': {'type': 'string', 'format': 'uuid'},
                        }
                    ],
                    'requestBody': {
                        'required': True,
                        'content': {
                            'application/json': {
                                'schema': {'$ref': '#/components/schemas/HoldCreateRequest'}
                            }
                        },
                    },
                    'responses': {
                        '201': {'description': 'Reserva temporária criada ou renovada'},
                        '400': {'description': 'Payload ou código de assento inválido'},
                        '401': {'description': 'Usuário não autenticado'},
                        '409': {'description': 'Conflito de poltrona já ocupada ou em reserva'},
                        '429': {'description': 'Limite de requisições excedido'},
                    },
                },
                'delete': {
                    'summary': 'Libera reservas temporárias do usuário autenticado na sessão',
                    'security': [{'sessionCookie': [], 'csrfHeader': []}],
                    'parameters': [
                        {
                            'name': 'session_uid',
                            'in': 'path',
                            'required': True,
                            'schema': {'type': 'string', 'format': 'uuid'},
                        },
                        {'name': 'seats', 'in': 'query', 'schema': {'type': 'string'}},
                    ],
                    'responses': {
                        '200': {'description': 'Poltronas liberadas'},
                        '401': {'description': 'Usuário não autenticado'},
                        '404': {'description': 'Sessão não encontrada'},
                    },
                },
            },
            '/api/v1/reservas/': {
                'get': {
                    'summary': 'Lista pedidos/reservas confirmadas do usuário autenticado',
                    'security': [{'sessionCookie': []}],
                    'parameters': [
                        {'name': 'code', 'in': 'query', 'schema': {'type': 'string'}},
                        {'name': 'payment_method', 'in': 'query', 'schema': {'type': 'string'}},
                        {'name': 'session_uid', 'in': 'query', 'schema': {'type': 'string', 'format': 'uuid'}},
                        {'name': 'page', 'in': 'query', 'schema': {'type': 'integer', 'minimum': 1}},
                        {'name': 'page_size', 'in': 'query', 'schema': {'type': 'integer', 'minimum': 1, 'maximum': 50}},
                    ],
                    'responses': {
                        '200': {'description': 'Lista paginada de reservas'},
                        '401': {'description': 'Usuário não autenticado'},
                    },
                }
            },
        },
    }
