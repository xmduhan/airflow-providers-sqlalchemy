def get_provider_info():
    return {
        'package-name': 'apache-airflow-providers-sqlalchemy',
        'name': 'Sqlalchemy',
        'description': '',
        'versions': ['2.2.0'],
        'additional-dependencies': ['apache-airflow>=2.1.0'],
        'integrations': [
            {
                'integration-name': 'Sqlalchemy',
                'external-doc-url': 'https://www.sqlalchemy.org/',
                'logo': 'https://www.sqlalchemy.org/img/sqla_logo.png',
                'tags': ['software'],
            }
        ],
        'operators': [
            {'integration-name': 'Sqlalchemy', 'python-modules': ['airflow.providers.sqlalchemy.operators.sqlalchemy']}
        ],
        'hooks': [
            {'integration-name': 'Sqlalchemy', 'python-modules': ['airflow.providers.sqlalchemy.hooks.sqlalchemy']}
        ],
        'hook-class-names': ['airflow.providers.sqlalchemy.hooks.sqlalchemy.SqlalchemyHook'],
        'connection-types': [
            {
                'hook-class-name': 'airflow.providers.sqlalchemy.hooks.sqlalchemy.SqlalchemyHook',
                'connection-type': 'sqlalchemy',
            }
        ],
    }
