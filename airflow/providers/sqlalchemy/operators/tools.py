import re

mask_char = '~'
flag = re.I | re.M | re.S
pattern1 = re.compile(r"""('.*?'|".*?"|/\*.*?\*/|\{\{.*?\}\}|\{\%.*?\%\}|--.*?(\n|$))""", flag)
pattern2 = re.compile(r"""begin.*?end\W*;\W*/|declare.*?begin.*?end\W*;\W*/|do\W*\$\$.*?\$\$;\W*/""", flag)
pattern3 = re.compile(r"""{%.*?%}\W*?""", flag)
pattern4 = re.compile(r"""^.*;\W*?$""", flag)

def mask(pattern, content, tail=''):
    le = 0
    masked_content = []
    for i in re.finditer(pattern, content):
        b, e = i.span()
        masked_content.append(content[le:b])
        masked_content.append(mask_char * (len(content[b: e]) - len(tail)))
        masked_content.append(tail)
        le = e
    masked_content.append(content[le:])
    return ''.join(masked_content)


def remove_delimiter(sql):
    """ """
    if re.match(pattern2, sql):
        return sql.split('/')[:-1]


def add_delimiter(sql):
    """ """

    return sql

def split(content, trace_marcos=False, keep_delimmiter=True):
    """ """
    content = content.strip()

    if len(content) == 0:
        return []
        
    if content[-1] != ';':
        content += ';'

    masked = mask(pattern1, content)
    masked = mask(pattern2, masked, ';')
    # print(masked)    
    macros_before = []
    l = 0
    for s in re.finditer(';', masked):
        b, e = s.span()
        delimiter = content[b:e]
        # print(delimiter)
        sql = content[l: b].strip()
        macros = re.findall(pattern3, sql)     
        if re.sub(pattern1, '', sql).strip():
            if keep_delimmiter:
                sql += delimiter
            if trace_marcos:
                sql = '\n'.join(macros_before) + '\n' + sql
            yield(sql.strip())
        macros_before.extend(macros)
        l = e
