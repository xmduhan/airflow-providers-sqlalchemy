from typing import Union, List, Optional, Mapping, Iterable
from airflow.models import BaseOperator
from . import tools

class BatchSQLOperator(BaseOperator):
    """ """
    template_fields = ('sql',)
    template_ext = ('.sql',)

    def __init__(
        self, 
        sql: Union[str, List[str]],
        get_hook: callable=lambda : None,
        parameters: Optional[Union[Mapping, Iterable]]=None,
        autocommit: bool=True,
        **kwargs
    ):
        """ """
        super().__init__(**kwargs)
        self.sql = sql     
        self.get_hook = get_hook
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
        self.hook = self.get_hook()
        try:
            sql = self.sql
            if isinstance(sql, str):
                contents = [sql]

            for i, content in enumerate(contents):
                for sql in tools.split(content, keep_delimmiter=False):
                    self.do_execute(sql)
        finally:
            self.hook = None
