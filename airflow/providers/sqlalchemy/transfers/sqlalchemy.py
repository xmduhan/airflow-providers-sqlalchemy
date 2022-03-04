
from imp import source_from_cache
from airflow.models import BaseOperator
from airflow.providers.sqlalchemy.hooks.sqlalchemy import SQLAlchemyHook
from .syntb import sync_table


class SyncTable(BaseOperator):
    """ """

    def __init__(
        self,
        src_conn_id, src_table_name, des_conn_id, des_table_name, 
        src_schema=None, des_schema=None, chunk_size=10000,
        if_exists='error', n_writers=1, n_readers=1, bucket_expr=0, 
        n_chunks=None, count=True, where='', progress=True, worker_stats=True,
        create_template='create table {schema}."{table_name}" ({column_list})',
        **kwargs
    ):
        super().__init__(**kwargs)
        self.src_conn_id = src_conn_id
        self.src_table_name = src_table_name
        self.des_conn_id = des_conn_id
        self.des_table_name = des_table_name
        self.src_schema = src_schema
        self.des_schema = des_schema
        self.chunk_size = chunk_size
        self.if_exists = if_exists
        self.n_writers = n_writers
        self.n_readers = n_readers
        self.bucket_expr = bucket_expr
        self.n_chunks = n_chunks
        self.count = count
        self.where = where
        self.progress = progress        
        self.worker_stats = worker_stats
        self.create_template = create_template

    def execute(self, context) -> None:
        src_engine = SQLAlchemyHook(conn_id=self.src_conn_id).get_sqlalchemy_engine()
        des_engine = SQLAlchemyHook(conn_id=self.des_conn_id).get_sqlalchemy_engine()
        sync_table(
            src_db=src_engine,

        )


