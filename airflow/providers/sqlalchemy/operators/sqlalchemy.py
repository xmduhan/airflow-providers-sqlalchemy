from typing import Union, List, Optional, Mapping, Iterable
from airflow.models import BaseOperator
from airflow.hooks.base import BaseHook 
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
    
    def do_execute(self, sql):
        sql = sql.strip()
        # print(f'sql:{sql}')
        if self.hook is None:
            self.log.info(f'Print statement: \n{sql}, parameters:{self.parameters}')
        else:
            self.hook.run(f'\n{sql}', autocommit=self.autocommit, parameters=self.parameters)
    
    def execute(self, context) -> None:
        """ """
        if self.conn_id is not None:
            conn = BaseHook.get_connection(self.conn_id)
            self.hook = conn.get_hook()
        else:
            self.hook = None
        try:
            sql = self.sql
            if isinstance(sql, str):
                contents = [sql]

            for i, content in enumerate(contents):
                for sql in tools.split(content, keep_delimmiter=False):
                    self.do_execute(sql)
        finally:
            self.hook = None