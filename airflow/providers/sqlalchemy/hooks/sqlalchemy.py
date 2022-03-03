from airflow.hooks.dbapi import DbApiHook

class SqlalchemyHook(DbApiHook):
    """ """
    conn_name_attr = 'sqlalchemy_conn_id'
    default_conn_name = 'sqlalchemy'
    conn_type = 'sqlalchemy'
    hook_name = 'Sqlalchemy'
    supports_autocommit = True

