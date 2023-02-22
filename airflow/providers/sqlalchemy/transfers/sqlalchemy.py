
from airflow.models import BaseOperator
from airflow.providers.sqlalchemy.hooks.sqlalchemy import SQLAlchemyHook
from .syntb import sync_table


class SyncTable(BaseOperator):
    """ """
    template_fields = ('src_table_name','des_table_name', 'src_schema', 'des_schema', 'where')

    def __init__(
        self,
        src_conn_id, src_table_name, des_conn_id, des_table_name, 
        src_schema=None, des_schema=None, chunk_size=10000,
        if_exists='error', n_writers=1, n_readers=1, bucket_expr=0, 
        n_chunks=None, count=True, where='', progress=True, worker_stats=True,
        create_template='create table {schema}.{table_name} ({column_list})',
        timeout_seconds=300, pg_use_copy=True, case_insensitive=True,
        **kwargs
    ):
        """ 
        `src_conn_id`  SQLAlchemyHook Id to src database
        `src_table_name` src table name
        `des_conn_id`  SQLAlchemyHook Id to des database
        `des_table_name` des table name
        `if_exists` {'error', 'keep', 'drop'}
        `n_writers` workers for insert data
        `n_reader` workers for select data
        `bucket_expr` used in select sql, result value must be [0, 1, 2, ..., n_reader-1]
            it splits select result into buckets.
        `bucket_expr` how to split data into buckets, must specify if n_readers > 1
        `n_chunks` specify chunks to fetch, just for testing running parameters for big table
        `count` need count table before sync?
        `where` add conditions for data selection
        `progress` need display progress info?
        `worker_stats` need print worker stats info after running
        `create_template` for add extern create options, eg: tablespace, partitions, hash key ...
        """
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
        self.timeout_seconds = timeout_seconds
        self.pg_use_copy = pg_use_copy
        self.case_insensitive = case_insensitive

    def execute(self, context) -> None:
        try:
            src_engine = SQLAlchemyHook(sqlalchemy_conn_id=self.src_conn_id).get_sqlalchemy_engine()
            des_engine = SQLAlchemyHook(sqlalchemy_conn_id=self.des_conn_id).get_sqlalchemy_engine()
            sync_table(
                src_db=src_engine,
                src_table_name=self.src_table_name,
                des_db=des_engine,
                des_table_name=self.des_table_name,
                src_schema=self.src_schema,
                des_schema=self.des_schema,
                chunk_size=self.chunk_size,
                if_exists=self.if_exists,
                n_writers=self.n_writers,
                n_readers=self.n_readers,
                bucket_expr=self.bucket_expr,
                n_chunks=self.n_chunks,
                count=self.count,
                where=self.where,
                progress=self.progress,
                worker_stats=self.worker_stats,
                create_template=self.create_template,
                timeout_seconds=self.timeout_seconds,
                pg_use_copy=self.pg_use_copy,
                case_insensitive=self.case_insensitive,
            )
        finally:
            src_engine.dispose()
            des_engine.dispose()

