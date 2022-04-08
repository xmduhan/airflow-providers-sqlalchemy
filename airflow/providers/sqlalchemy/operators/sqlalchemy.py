from typing import Union, List, Optional, Mapping, Iterable
from airflow.models import BaseOperator
from pendulum import datetime
from datetime import datetime as dt
from airflow.providers.sqlalchemy.hooks.sqlalchemy import SQLAlchemyHook
from . import tools

class BatchSQLOperator(BaseOperator):
    """ """
    template_fields = ('sql',)
    template_ext = ('.sql',)

    def __init__(
        self, sql, conn_id=None,
        parameters: Optional[Union[Mapping, Iterable]]=None,
        autocommit: bool=True,
        **kwargs
    ):
        """ """
        super().__init__(**kwargs)
        self.sql = sql     
        self.conn_id = conn_id
        self.autocommit = autocommit
        self.parameters = parameters         
        self.hook = None
    
    def do_execute(self, sql):
        begin_time = dt.now()
        sql = sql.strip()
        # print(f'sql:{sql}')
        if self.conn_id is None:
            self.log.info(f'Print statement: \n{sql}, parameters:{self.parameters}')
        else:
            if self.hook is None:
                self.hook = SQLAlchemyHook(self.conn_id)
            self.hook.run(f'\n{sql}', autocommit=self.autocommit, parameters=self.parameters)
        end_time = dt.now()
        sql_execution_time = (end_time - begin_time).total_seconds()
        print(f'SQL execution time: {sql_execution_time:.3f}s')
    
    def execute(self, context) -> None:
        """ """
        sql = self.sql
        if isinstance(sql, str):
            contents = [sql]

        for i, content in enumerate(contents):
            for sql in tools.split(content, keep_delimmiter=False):
                self.do_execute(sql)