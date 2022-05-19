from typing import Union, List, Optional, Mapping, Iterable
from airflow.models import BaseOperator
from numpy import record
from pendulum import datetime
from datetime import datetime as dt
from airflow.providers.sqlalchemy.hooks.sqlalchemy import SQLAlchemyHook
from airflow.sensors.base import BaseSensorOperator
from pprint import pprint
from . import tools
import jinja2

class BatchSQLOperator(BaseOperator):
    """ """
    template_fields = ('sql',)
    template_ext = ('.sql',)

    def __init__(
        self, sql, conn_id=None,
        parameters: Optional[Union[Mapping, Iterable]]=None,
        autocommit: bool=True,
        fake=False,
        **kwargs
    ):
        """ """
        super().__init__(**kwargs)
        if sql.endswith('.sql'):
            # TODO: 除了self.params还有其他参数需要加进来
            sql = jinja2.Template(sql).render(**self.params)
        self.sql = sql     
        self.conn_id = conn_id
        self.autocommit = autocommit
        self.parameters = parameters         
        self.hook = None
        self.fake=fake
    
    def do_execute(self, sql):
        begin_time = dt.now()
        sql = sql.strip()
        # print(f'sql:{sql}')
        if self.conn_id is None or self.fake:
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


class BatchSQLSensor(BaseSensorOperator):
    """ """
    ui_color = '#7c7287'

    template_fields = ('sql',)
    template_ext = ('.hql', '.sql',)


    def __init__(self, conn_id, sql,
        parameters=None, success=None, failure=None, fail_on_empty=False, 
        **kwargs
    ):
        """ """
        self.conn_id = conn_id
        self.sql = sql
        self.parameters = parameters
        self.success = success
        self.failure = failure
        self.fail_on_empty = fail_on_empty
        self.hook = None
        super().__init__(**kwargs)

    def _get_hook(self):
        """ """
        if self.hook is None:
            self.hook = SQLAlchemyHook(self.conn_id)
        return self.hook

    def poke(self, context):
        """ """
        hook = self._get_hook()
        sql = self.sql
        sqls = list(tools.split(sql, keep_delimmiter=False))
        for i, sql in enumerate(sqls, 1):
            if i != len(sqls):
                hook.run(sql)                 
                continue
            print(sql)
            records = hook.get_records(sql)
            sep = '===========  sql results ==========='
            print(sep)
            pprint(records)
            print(sep)

        return records[0][0]           