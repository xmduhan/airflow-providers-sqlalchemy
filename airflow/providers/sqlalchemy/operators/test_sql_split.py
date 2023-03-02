from . import tools
from textwrap import dedent

def test_dump():
    content = dedent("""
    select * from dual
    """)
    sqls = list(tools.split(content, keep_delimmiter=False))
    assert sqls[0] == 'select * from dual'
    assert len(sqls) == 1

def test_simple():
    content = dedent("""
    select * from dual;
    select * from dual;
    """)
    sqls = list(tools.split(content, keep_delimmiter=False))
    assert sqls[0] == 'select * from dual'
    assert sqls[1] == 'select * from dual'
    assert len(sqls) == 2


def test_semicolon():
    content = dedent("""
    select * from dual where ';' = ';';
    select * from "some;table;name";
    -- some comments ;
    select * from dual;
    /* other comments ; */
    select * from dual;
    {% ; %}
    select * from dual;
    {{ ; }}
    select * from dual;    
    """)


    sqls = list(tools.split(content, keep_delimmiter=False))
    for i, sql in enumerate(sqls):        
        print(f"""assert sqls[{i}] == {repr(sql)}""")
    assert sqls[0] == "select * from dual where ';' = ';'"
    assert sqls[1] == 'select * from "some;table;name"'
    assert sqls[2] == '-- some comments ;\nselect * from dual'
    assert sqls[3] == '/* other comments ; */\nselect * from dual'
    assert sqls[4] == '{% ; %}\nselect * from dual'
    assert sqls[5] == '{{ ; }}\nselect * from dual'
    assert len(sqls) == 6


def test_begin_end():
    content = dedent("""
    select * from dual;
    begin
      begin
         null;
      end;
    end;
    /
    select * from dual;
    begin
      begin
         begin
           insert into "some;user"."somme;table;" 
           select * from dual;
           commit;
         end;
      end;
    end;
    /
    declare
      a number;
    begin
      null;
    end;
    /
    declare
      a number;
    begin
      null;
    end ;
    /
    """)
    sqls = list(tools.split(content, keep_delimmiter=False))
    for i, sql in enumerate(sqls):        
        print(f"""assert sqls[{i}] == {repr(sql)}""")
    assert sqls[0] == 'select * from dual'
    assert sqls[1] == 'begin\n  begin\n     null;\n  end;\nend;'
    assert sqls[2] == 'select * from dual'
    assert sqls[3] == 'begin\n  begin\n     begin\n       insert into "some;user"."somme;table;" \n       select * from dual;\n       commit;\n     end;\n  end;\nend;'
    assert sqls[4] == 'declare\n  a number;\nbegin\n  null;\nend;'
    assert sqls[5] == 'declare\n  a number;\nbegin\n  null;\nend ;'
    assert len(sqls) == 6


def test_comments():
    content = dedent("""
    /* 1 */
    select * from dual;
    /* 2 */
    begin
      null;
    end;
    /
    /* 3 
    
    */
    select * from dual;
    -- 4 ;
    select * from dual;    
    /* end of file should not be fetched */
    -- the same""")
    sqls = list(tools.split(content, keep_delimmiter=False))
    for i, sql in enumerate(sqls):        
        print(f"""assert sqls[{i}] == {repr(sql)}""")
    assert sqls[0] == '/* 1 */\nselect * from dual'
    assert sqls[1] == '/* 2 */\nbegin\n  null;\nend;'
    assert sqls[2] == '/* 3 \n\n*/\nselect * from dual'
    assert sqls[3] == '-- 4 ;\nselect * from dual'
    assert len(sqls) == 4

def test_trace_marcos():
    content = dedent("""
    {% a = 1 %}
    select * from dual where {{ a }} = 1;
    {% b = 2 %}
    select * from dual where {{ b }} > {{ a }};
    {% c = 3 %}
    select * from dual where {{ c }} = {{ a }} + {{ b }};    
    """)
    sqls = list(tools.split(content, keep_delimmiter=False))
    for i, sql in enumerate(sqls):        
        print(f"""assert sqls[{i}] == {repr(sql)}""")
    assert sqls[0] == '{% a = 1 %}\nselect * from dual where {{ a }} = 1'
    assert sqls[1] == '{% b = 2 %}\nselect * from dual where {{ b }} > {{ a }}'
    assert sqls[2] == '{% c = 3 %}\nselect * from dual where {{ c }} = {{ a }} + {{ b }}'

    sqls = list(tools.split(content, trace_marcos=True, keep_delimmiter=False))
    for i, sql in enumerate(sqls):        
        print(f"""assert sqls[{i}] == {repr(sql)}""")
    assert sqls[0] == '{% a = 1 %}\nselect * from dual where {{ a }} = 1'
    assert sqls[1] == '{% a = 1 %}\n{% b = 2 %}\nselect * from dual where {{ b }} > {{ a }}'
    assert sqls[2] == '{% a = 1 %}\n{% b = 2 %}\n{% c = 3 %}\nselect * from dual where {{ c }} = {{ a }} + {{ b }}'



def test_split_double_times():
    """ should be fine to do duplicated split"""
    content = dedent("""
    select * from dual;
    begin
      null;
    end;
    /
    """)
    sqls = list(tools.split(content))
    for i, sql in enumerate(sqls):     
        assert sql == list(tools.split(sql))[0]

def test_no_semicolon_in_the_end():
    """ """
    content = dedent("""
    select * from dual;
    select * from dual
    """)
    sqls = list(tools.split(content, keep_delimmiter=False))
    print(sqls[0])
    assert sqls[0] == 'select * from dual'
    assert sqls[1] == 'select * from dual'

def test_zero_length_string():
    """ """
    content = '   '
    sqls = list(tools.split(content, keep_delimmiter=False))
    assert len(sqls) == 0

  
def test_pg_block():
    """ """
    content = dedent("""
    select 1;
    do $$
    begin
      null;
    end$$;
    /
    select 2;
    """)
    sqls = list(tools.split(content, keep_delimmiter=False))
    assert len(sqls) == 3
    sqls[0] = 'select 1'
    sqls[1] = dedent("""
    do $$
    begin
      null;
    end;
    """)
    sqls[2] = 'select 2'
    
    
