import os
import sys
import zmq
import uuid
import types
import yaml
from time import sleep
# from multiprocessing import Process
import sqlparse
from billiard.context import Process
import shutil
import tempfile
import sqlalchemy as sa
from sqlalchemy import create_engine, MetaData, Table, func, select, insert
from sqlalchemy.engine import Engine
from sqlalchemy.schema import CreateTable
from datetime import datetime

import io
import csv

from timeit import default_timer as timer
from time import process_time
from collections import Counter, defaultdict
from functools import reduce
from operator import add
from .util import as_generic, has_table
import re
from more_itertools import flatten


if sa.__version__ < '1.4':
    Table.to_metadata = Table.tometadata

# A little operation to ibm_db_sa
try:
    from ibm_db_sa.ibm_db import DB2Dialect_ibm_db as ibm_db
    if getattr(ibm_db, 'get_pk_constraint').__module__ == 'sqlalchemy.engine.interfaces':
        def get_pk_constraint(self, conn, table_name, schema=None, **kw):
            return {
                "constrained_columns": self._reflector.get_primary_keys(
                    conn, table_name, schema=schema, **kw
                )
            }
        ibm_db.get_pk_constraint = get_pk_constraint
    if getattr(ibm_db, 'get_indexes').__module__ == 'ibm_db_sa.base':
        def get_indexes(self, conn, table_name, schema=None, **kw):
            return []
        ibm_db.get_indexes = get_indexes
    ibm_db.supports_statement_cache = False
except:
    pass

def print_stats_info(worker_times, width=12):
    print('-' * (width + 2) * 4 + '-')
    worker_times = {k: worker_times[k] for k in sorted(worker_times)}
    header = '| {:<%d}' % (width, ) * 4 + '|'
    data = '| {:<%d}| {:<%d.3f}| {:<%d.3f}| {:<%d}|' % (width, width, width, width)
    print(header.format('name', 'wall time', 'cpu time', 'runs'))
    print(('|' + '-' * (width + 1) ) * 4 + '|')
    for name, times in worker_times.items():
        stat = reduce(add, (map(Counter, times)))
        print(data.format(name, *stat.values()))
    print('-' * (width + 2) * 4 + '-')


def writer_routine(tid, path, engine, insert_sql, chunk_size, pg_use_copy, des_table_fullname):
    """ """
    # Create
    context = zmq.Context.instance()
    resp = context.socket(zmq.REP)
    resp.bind(f'ipc://{path}/writer[{tid}].ipc')

    # Perpare database resource
    engine = create_engine(engine.url)
    connection = engine.connect()
    dbapi = connection.connection.connection
    cursor = dbapi.cursor()

    def executemany(cursor, sql, argslist):
        cursor.executemany(sql, argslist)
    try:
        # Optimization for postgresql
        if engine.dialect.name == 'postgresql':

            if pg_use_copy:
                def executemany(cursor, sql, argslist):
                    sio = io.StringIO()
                    csvwt = csv.writer(sio, quoting=csv.QUOTE_MINIMAL)
                    csvwt.writerows(argslist)
                    sio.seek(0)
                    cursor.copy_expert(f"COPY {des_table_fullname} FROM stdin WITH (FORMAT csv)", sio)
            else:
                from psycopg2.extras import execute_batch
                def executemany(cursor, sql, argslist):
                    execute_batch(cursor, sql, argslist, page_size=chunk_size)

        if engine.dialect.name == 'ibm_db_sa':
            def executemany(cursor, sql, argslist):
                """ """
                pattern = re.compile('(.|\n)*insert.*values.*(?P<values>\(.+\))', re.I)
                m = pattern.match(sql)
                insert_sql_multiple = ',\n'.join([sql] + [m.groupdict()['values']] * (len(argslist) - 1))
                cursor.execute(insert_sql_multiple, list(flatten(argslist)))

        # If paramstyle if pyformat,
        # Change it to ANSI C for call executemany with tuple list
        if engine.dialect.paramstyle == 'pyformat':
            insert_sql = insert_sql % defaultdict(lambda : '%s')
        # print(insert_sql)

        # Wait for startup signal
        recv = resp.recv_pyobj()
        resp.send_pyobj({
            'result': 'ok',
            'name': f'writer[{tid}]',
            'times': {'wall_time': 0,'cpu_time': 0, 'count': 0}
        })

        while True:
            recv = rows = resp.recv_pyobj()
            if recv == 'quit':
                print(f'writer[{tid}]: recive quit command!')
                break

            wall_time_begin = timer()
            cpu_time_begin = process_time()

            # print(f'writer[{tid}]: recv()=[{len(rows)}]')
            # Insert rows into table
            # print(insert_sql)
            executemany(cursor, insert_sql, rows)
            dbapi.commit()

            cpu_time_end = process_time()
            wall_time_end = timer()
            wall_time = wall_time_end - wall_time_begin
            cpu_time = cpu_time_end - cpu_time_begin

            # Send reply back to client
            resp.send_pyobj({
                'result': 'ok',
                'name': f'writer[{tid}]',
                'times': {
                    'wall_time': wall_time,
                    'cpu_time': cpu_time,
                    'count': 1
                },
                'rowcount': len(rows)
            })
    except Exception as e:
        print(f'writer[{tid}]: {e}')
    finally:
        print(f'writer[{tid}]: connection is closed')
        connection.close()
        engine.dispose()
        resp.close()
        context.destroy()
        print(f'writer[{tid}]: done')


def reader_routine(tid, path, engine, select_sql, chunk_size):
    """ """
    # Initial ZMQ
    context = zmq.Context.instance()
    resp = context.socket(zmq.REP)
    resp.bind(f'ipc://{path}/reader[{tid}].ipc')

    # Perpare database resource
    engine = create_engine(engine.url)
    connection = engine.connect()
    dbapi = connection.connection.connection
    try:
        # Construct cursor
        if engine.dialect.name == 'postgresql':
            cursor = dbapi.cursor(f'reader_cursor_{tid}')
            cursor.itersize = chunk_size
        else:
            cursor = dbapi.cursor()

        # Execuate sql
        cursor.execute(select_sql, [tid])

        # Wait for startup signal
        recv = resp.recv_pyobj()

        wall_time_begin = timer()
        cpu_time_begin = process_time()
        rows = cursor.fetchmany(chunk_size)
        while rows:
            # Calculate times
            cpu_time_end = process_time()
            wall_time_end = timer()
            wall_time = wall_time_end - wall_time_begin
            cpu_time = cpu_time_end - cpu_time_begin

            # Send reply back to client
            #  print(f'reader[{tid}]: send()=[{len(rows)}]')
            resp.send_pyobj({
                'result': 'ok',
                'rows': rows,
                'name': f'reader[{tid}]',
                'times': {
                    'wall_time': wall_time,
                    'cpu_time': cpu_time,
                    'count': 1
                }
            })

            # Wait for next run signal
            recv = resp.recv_pyobj()
            if recv == 'quit':
                break

            # Go fetch next rows
            wall_time_begin = timer()
            cpu_time_begin = process_time()
            rows = cursor.fetchmany(chunk_size)
        # Reach Here mean rows is []
        print(f'reader[{tid}]: no more data, quit!')
        resp.send_pyobj({'result': 'quit'})
    except Exception as e:
        print(f'reader[{tid}]: {e}')
    finally:
        print(f'reader[{tid}]: connection is closed')
        connection.close()
        engine.dispose()
        resp.close()
        context.destroy()
        print(f'reader[{tid}]: done')
    # print(f'reader[{tid}]: quit')


def sync_table(
        src_db, src_table_name, des_db, des_table_name,
        src_schema=None, des_schema=None, chunk_size=2000,
        if_exists='error', n_writers=1, n_readers=1, bucket_expr=0,
        n_chunks=None, count=True, where='', progress=True, worker_stats=True,
        create_template='create table {schema}.{table_name} ({column_list})',
        timeout_seconds=300, wait_for_clean=3, pg_use_copy=True, case_insensitive=True,
        cascade=False,
    ):
    """
    `src_db`, `des_db` sqlalchemy connect string or engine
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
    assert not (n_readers > 1 and bucket_expr == 0), 'set multiple readers must specify bucket_expr'
    assert if_exists in ('error', 'keep', 'drop', 'truncate'), 'if_exists must in ("error", "keep", "drop", "truncate")'

    wall_time_begin = timer()
    cpu_time_begin = process_time()

    src_engine = src_db if isinstance(src_db, Engine) else create_engine(src_db)
    des_engine = des_db if isinstance(des_db, Engine) else create_engine(des_db)
    src_schema = src_schema or src_engine.url.username
    des_schema = des_schema or des_engine.url.username

    if case_insensitive:
        src_table_name = src_table_name.lower()
        des_table_name = des_table_name.lower()
        if src_schema:
            src_schema = src_schema.lower()
        if des_schema:
            des_schema = des_schema.lower()

    # Load src_table meta data
    src_meta_data = MetaData(bind=src_engine)
    src_table = Table(src_table_name, src_meta_data,
        autoload=True, resolve_fks=False, schema=src_schema)
    for column in src_table.columns:
        column.type = as_generic(column.type)

    # Create table in des database
    des_meta_data = MetaData(bind=des_engine)
    # Create a copy src_table in a meta copy (just with different table_name and schema)
    # then we can copy it to des meta safely, without worrying about case problem.
    # _src_meta_data = MetaData(bind=src_engine)
    # _src_table = Table(des_table_name, _src_meta_data,
    #     autoload=False, resolve_fks=False, schema=des_schema)
    # des_table = _src_table.to_metadata(des_meta_data)
    # If we specify table_name in to_metadata,
    # SA has not chance to fix the case problem between different database
    des_table = src_table.to_metadata(
        des_meta_data, schema=des_schema, name=des_table_name)

    if has_table(des_engine, des_table_name, des_schema):
        if if_exists == 'drop':
            des_table.drop()

    des_connection = des_engine.connect()
    des_dbapi = des_connection.connection.connection
    des_cursor = des_dbapi.cursor()

    if if_exists not in ['keep', 'truncate']:
    # if not has_table(des_engine, des_table_name, des_schema):
        # des_table.create()
        # TODO: should create table use create template
        create_sql = CreateTable(des_table)
        # create_sql.bind=des_engine
        for c in create_sql.columns:
            c.bind = des_engine
            if str(c.element.type) == 'VARCHAR':
                c.element.type.length = c.element.type.length if c.element.type.length else 4000
        column_list = ','.join([str(c) for c in create_sql.columns])
        create_sql = create_template.format(
            schema=des_table.schema,
            table_name=des_table.name,
            column_list=column_list
        )
        create_sql = str(create_sql)
        print('\n---------create sql ------------')
        print('\n' + ',\n'.join(create_sql.split(',')))
        print('\n---------create sql ------------')
        des_cursor.execute(create_sql)
        des_dbapi.commit()

    if if_exists == 'truncate':
        des_cursor.execute(f'truncate table {des_table.schema}.{des_table.name}')
        des_dbapi.commit()

    des_connection.close()
    des_engine.dispose()

    # Try to count it if need
    if count:
        print(f'Counting table {src_table.fullname} ... ')
        src_connection = src_engine.connect()
        src_dbapi = src_connection.connection.connection
        src_cursor = src_dbapi.cursor()
        count_sql = select([func.count()]).select_from(src_table)
        count_sql = count_sql.where(sa.text(where))
        count_sql = str(count_sql)
        print('\n---------count sql ------------')
        print('\n' + sqlparse.format(count_sql, reindent=True, keyword_case='lower'))
        print('\n---------count sql ------------')
        src_cursor.execute(count_sql)
        n_total_rows = src_cursor.fetchone()[0]
        print(f'(ok)')
        print(f'Total rows: {n_total_rows}')
        src_connection.close()
        src_engine.dispose()
    else:
        n_total_rows = None

    # start zmq context
    context = zmq.Context.instance()

    # Create temp directory
    tempdir = tempfile.TemporaryDirectory()
    path = tempdir.name

    # Dict for save times
    worker_times = defaultdict(list)

    # Perpare select SQL
    select_sql = src_table.select()
    select_sql = select_sql.where(sa.text(where))
    select_sql = select_sql.where(sa.text(f'{bucket_expr} = :1'))
    select_sql = str(select_sql)
    if src_engine.dialect.paramstyle == 'pyformat':
        select_sql = select_sql % defaultdict(lambda : '%s')
    print('\n---------select sql ------------')
    print('\n' + sqlparse.format(select_sql, reindent=True, keyword_case='lower'))
    print('\n---------select sql ------------')

    # Perpare insert SQL
    insert_sql = des_table.insert()
    insert_sql = str(insert_sql)
    print('\n---------insert sql ------------')
    print('\n' + sqlparse.format(insert_sql, reindent=True, keyword_case='lower'))
    print('\n---------insert sql ------------')

    # timeout
    timeout = {}

    # Create Reader processes
    readers = zmq.Poller()
    reader_processes = []

    for tid in range(n_readers):
        process = Process(
            target=reader_routine,
            args=(tid, path, src_engine, select_sql, chunk_size)
        )
        process.daemon = True
        process.start()

        reader = context.socket(zmq.REQ)
        reader.connect(f'ipc://{path}/reader[{tid}].ipc')
        reader.send_pyobj('go')

        readers.register(reader, zmq.POLLIN)
        reader_processes.append(process)


    # Create writer processes
    writers = zmq.Poller()
    writer_processes = []

    des_table_fullname = '{schema}.{table_name}'.format(
        schema=des_table.schema, table_name=des_table.name)

    for tid in range(n_writers):
        # Create writer threads
        process = Process(
            target=writer_routine,
            # args=(tid, path, des_engine, insert_sql, chunk_size)
            args=(tid, path, des_engine, insert_sql, chunk_size, pg_use_copy, des_table_fullname)
        )
        process.daemon = True
        process.start()

        # Create socket to contact them
        writer = context.socket(zmq.REQ)
        writer.connect(f'ipc://{path}/writer[{tid}].ipc')
        writer.send_pyobj('go')

        writers.register(writer, zmq.POLLIN)
        writer_processes.append(process)

    n_chunks_fetched = 0
    n_chunks_inserted = 0
    n_rows_inserted = 0
    def print_progress():
        elapsed_seconds = timer() - wall_time_begin
        rows_per_second = round(n_rows_inserted / elapsed_seconds)
        if progress:
            pct = '?' if n_total_rows is None else round(n_rows_inserted / n_total_rows * 100, 2)
            print(
                f'[{n_chunks_inserted}]: '
                f'({n_rows_inserted}/{n_total_rows or "?"}) '
                f'rows inserted ({pct}%) '
                f'elapsed seconds: {elapsed_seconds: .2f} '
                f'rows/sencod: {rows_per_second} '
            )

    def clean():
        """ Do clean work """
        for writer, flag in writers.poll(1):
            if flag == zmq.POLLIN:
                writer.recv_pyobj()
                writer.send_pyobj('quit')
                writer.close()

        for reader, flag in readers.poll(1):
            if flag == zmq.POLLIN:
                reader.recv_pyobj()
                reader.send_pyobj('quit')
                reader.close()

        sleep(wait_for_clean)

        for process in reader_processes + writer_processes:
            try: process.terminate()
            except: pass

        context.destroy()
        tempdir.cleanup()

    def raise_timeout_exception():
        print('Fatal: Time out check fail')
        raise Exception('Timeout Exception!')

    def writer_generator():
        while True:
            i = 0
            for writer, flag in dict(writers.poll(1000 * timeout_seconds)).items():
                i += 1
                if flag == zmq.POLLIN:
                    yield writer
            if i == 0:
                raise_timeout_exception()
    wg = writer_generator()

    try:
        # Data fetch and insert loop
        n_reader_alive = n_readers
        while n_reader_alive:
            # Drive reader fetch data until reach endpoint
            i = 0
            for reader, flag in dict(readers.poll(1000 * timeout_seconds)).items():
                i += 1
                if flag == zmq.POLLIN:
                    reader_recv = reader.recv_pyobj()

                    if reader_recv['result'] == 'quit':
                        timeout.pop(readers, None)
                        n_reader_alive -= 1

                    if reader_recv['result'] == 'ok':
                        n_chunks_fetched += 1
                        if n_chunks_fetched <= (n_chunks or sys.maxsize):
                            reader.send_pyobj('go')
                            timeout[reader] = timer()
                            worker_times[reader_recv['name']].append(reader_recv['times'])

                            writer = next(wg)
                            writer_recv = writer.recv_pyobj()
                            writer.send_pyobj(reader_recv['rows'])
                            timeout[writer] = timer()
                            worker_times[writer_recv['name']].append(writer_recv['times'])
                            if writer_recv.get('rowcount') is not None:
                                n_rows_inserted += writer_recv['rowcount']
                                n_chunks_inserted += 1
                                print_progress()
                        else:
                            reader.send_pyobj('quit')
            if i == 0:
                raise_timeout_exception()

            current_time = timer()
            for t in timeout.values():
                # Timeout check
                if current_time - t > timeout_seconds:
                    raise_timeout_exception()

        print('main: all readers quit!')

        # Send all writer quit signal
        for writer, _ in writers.sockets:
            poller = zmq.Poller()
            poller.register(writer, zmq.POLLIN)
            if poller.poll(1000 * timeout_seconds) == []:
                raise_timeout_exception()
            writer_recv = writer.recv_pyobj()
            if writer_recv.get('rowcount') is not None:
                n_chunks_inserted += 1
                n_rows_inserted += writer_recv['rowcount']
                print_progress()
            worker_times[writer_recv['name']].append(writer_recv['times'])
            writer.send_pyobj('quit')
    except Exception as e:
        print(f'main: {e}')
        raise e
    finally:
        clean()

    wall_time_end = timer()
    wall_time = wall_time_end - wall_time_begin
    cpu_time_end = process_time()
    cpu_time = cpu_time_end - cpu_time_begin
    print(f'Total {n_rows_inserted} rows inserted.')
    print(f'Total wall time: {wall_time:.3f}, Main process cpu time: {cpu_time:.3f}')
    if worker_stats:
        print_stats_info(worker_times, width=12)
