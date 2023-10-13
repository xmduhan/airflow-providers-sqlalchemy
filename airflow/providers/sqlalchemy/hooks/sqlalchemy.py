# from airflow.hooks.dbapi import DbApiHook
from airflow.providers.common.sql.hooks.sql import DbApiHook
from urllib.parse import quote_plus, urlunsplit

class SQLAlchemyHook(DbApiHook):
    """ """
    conn_name_attr = 'sqlalchemy_conn_id'
    default_conn_name = 'sqlalchemy'
    conn_type = 'sqlalchemy'
    hook_name = 'SQLAlchemy'
    supports_autocommit = False


    def get_uri(self) -> str:
        """ """
        conn = self.get_connection(getattr(self, self.conn_name_attr))
        login = ''
        if conn.login:
            login = f'{quote_plus(conn.login)}:{quote_plus(conn.password)}@'
        host = conn.host
        if conn.port is not None:
            host += f':{conn.port}'
        schema = conn.schema or ''
        conn_type = conn.extra_dejson.get('driver', conn.conn_type)
        return urlunsplit((conn_type, f'{login}{host}', schema, '', ''))

    def get_conn(self):
        """ """
        return self.get_sqlalchemy_engine().connect().connection.connection

