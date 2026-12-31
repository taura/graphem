#!/usr/bin/env python3
"""
txt2sql
"""
import re
import sqlite3
import sys

dbg = 0

# the table used until --table is given
DEFAULT_TABLE = "result"

# x=y x:=y
COLUMN_VAL_PAT = re.compile("([^:=]+)(:?=)(.*)")

def Ws(msg):
    """
    write msg to stdout
    """
    sys.stdout.write(msg)

def Es(msg):
    """
    write msg to stderr
    """
    sys.stderr.write(msg)

try:
    import udf
    Es("udf module loaded\n")
except ImportError:
    udf = None

def interpret(column, val_str):
    """
    interpret a colum string
    """
    parse_func = "parse_%s" % column
    if hasattr(udf, parse_func):
        fun = getattr(udf, parse_func)
        return fun(val_str)
    try:
        return int(val_str)
    except ValueError:
        pass
    try:
        return float(val_str)
    except ValueError:
        pass
    if isinstance(val_str, bytes):
        try:
            return val_str.decode("utf-8")
        except ValueError:
            pass
    return val_str

def do_sql(db_cur, cmd, vals=()):
    """
    do sql statement cmd
    """
    if dbg >= 2:
        Es("%s; %s\n" % (cmd, vals))
    try:
        db_cur.execute(cmd, vals)
    except Exception as exc:
        Es("sql cmd %s; vals=%s caused an error %s\n"
           % (cmd, vals, exc.args))

def valid_column_name(col):
    """
    make it a valid column name
    """
    col = col.replace(":", "_")
    col = col.replace("-", "_")
    return col

def set_column(column, val, columns, column_vals):
    """
    set column
    """
    if column not in columns:
        columns.append(column)
    column_vals[column] = interpret(column, val)

def apply_ctxt_regexp(line, regexp, columns, column_vals):
    """
    apply ctxt regexp
    """
    match = regexp.search(line)
    if match:
        for column, val in match.groupdict().items():
            set_column(column, val, columns, column_vals)
        return 1
    return 0

def drop_table(db_cur, table_name, tables):
    """
    drop table table_name
    """
    # forget it, so that it is created again when a row is added
    tables.pop(table_name, None)
    Es("dropping table %s\n" % table_name)
    drop_cmd = ("drop table if exists %s" % table_name)
    do_sql(db_cur, drop_cmd)

def apply_row_regexp(db_cur, line, regexp, table_name,
                     tables, columns, column_vals):
    """
    apply row regexp
    """
    res = apply_ctxt_regexp(line, regexp, columns, column_vals)
    if res:
        match = regexp.search(line)
        assert match, (regexp, line)
        if table_name not in tables:
            Es("creating table %s with columns (%s) if not exists\n"
               % (table_name, ",".join(columns)))
            create_cmd = ("create table if not exists %s (%s)"
                          % (table_name, ",".join(columns)))
            do_sql(db_cur, create_cmd)
            tables[table_name] = None
        insert_cmd = ("insert into %s (%s) values (%s)"
                      % (table_name, ",".join(columns),
                         ",".join(["?"] * len(columns))))
        do_sql(db_cur, insert_cmd,
               tuple([column_vals.get(column) for column in columns]))
        return 1
    return 0

# ------ exe = ./mtouch_rand_rand region_sz = 73720277 ------
# touch 73720277 bytes 368601385 times
#   0 : 82.853196 sec to touch 368601385 times (224.777224 nsec/touch)
#   1 : 82.768455 sec to touch 368601385 times (224.547325 nsec/touch)
#   2 : 82.769757 sec to touch 368601385 times (224.550857 nsec/touch)
#   3 : 82.678061 sec to touch 368601385 times (224.302090 nsec/touch)
#   4 : 82.860049 sec to touch 368601385 times (224.795816 nsec/touch)
# ------ exe = ./mtouch_seq_seq region_sz = 103208387 ------
# touch 103208387 bytes 516041935 times
#   0 : 11.172545 sec to touch 516041935 times (21.650460 nsec/touch)
#   1 : 10.623999 sec to touch 516041935 times (20.587472 nsec/touch)
#   2 : 10.624042 sec to touch 516041935 times (20.587556 nsec/touch)
#   3 : 10.624235 sec to touch 516041935 times (20.587929 nsec/touch)
#   4 : 10.624011 sec to touch 516041935 times (20.587496 nsec/touch)

#
# usage
#
# ./txt2sql --exp "------ exe = (?P<exe>[^ ]+) region_sz = (?P<region_sz>\d+)" \
#           --row "\d+ : (?P<sec>[^ ]+) sec to touch ..."

def process_file(db_cur, txt_file, ctxt_regexps, row_regexps,
                 table_name, tables, columns, column_vals):
    """
    process file
    """
    if table_name in tables:
        do_sql(db_cur, ('select count(*) from %s where file="%s"'
                        % (table_name, txt_file)))
        (n_files,) = db_cur.fetchone()
        if n_files > 0:
            Es("%s already loaded\n" % txt_file)
            return
    set_column("file", txt_file, columns, column_vals)
    if txt_file == "":
        txt_fp = sys.stdin
    else:
        txt_fp = open(txt_file, "r")
    line_no = 0
    for line in txt_fp:
        line_no = line_no + 1
        set_column("line", line_no, columns, column_vals)
        if dbg >= 3:
            Es("processing line: %s\n" % line.rstrip())
        for _, regexp, col in ctxt_regexps:
            if apply_ctxt_regexp(line, regexp, columns, column_vals):
                col[0] = col[0] + 1 # ???
        for _, regexp, col in row_regexps:
            if apply_row_regexp(db_cur, line, regexp, table_name,
                                tables, columns, column_vals):
                col[0] = col[0] + 1 # ???
    if txt_file != "":
        txt_fp.close()

def safe_re_compile(exp):
    """
    safely compile regexp
    """
    try:
        return re.compile(exp)
    except re.error as exc:
        Es("error: regexp '%s' %s\n" % (exp, exc.args))
        return None

def safe_atoi(num_str):
    """
    safely atoi
    """
    try:
        return int(num_str)
    except ValueError:
        return None

def show_help():
    """
    show help string
    """
    help_string = r"""usage:

  txt2sql db_file arg arg arg ...

Each arg is one of --exp REGEXP, --row REGEXP, --table TABLE, --file FILE, and --drop.

This program reads text file(s) and create a sqlite database according to 
specified regular expressions.  A simple example:
A text file exp.log contains the following.
---------------
./a.out 3 
running time: 32.4 sec
./a.out 6 
running time: 27.8 sec
---------------
This program can create a database like the following (among others).
-------------------
|file   |x|runtime|
|exp.log|3|32.4   |
|exp.log|6|27.8   |
-------------------
This is achieved by
  txt2sql a.db --table a_out_runtime \
               --exp './a.out (?P<x>.*)' \
               --row 'running time: (?P<runtime>.*) sec' \
               --file exp.log

Arguments are processed from left to right, so their order matters.
A file is loaded into the current table, with the --exp and --row given
so far.

--table TABLE makes TABLE the current table. It is 'result' at the beginning.
--drop drops the table the results are going to be written to, if it
exists.  It takes effect right before the first file is loaded into the
table, so --drop --table foo and --table foo --drop both drop foo.  If
files are loaded into several tables after --drop, each is dropped once.
Each --exp REGEXP specifies a regular expression the command should
pay attention to.  You can specify as many --exp options as you like.
For each line that matches the expression, it extracts the part
enclosed by parens (i.e., (?P<x>.*) in this example, and remembers the
string as the specified name (i.e., 'x' in this case).  Each such name
becomes a column name of the table. Note that the regular expression
is Python's notation.  The effect of --exp is simply to
'remember' the current value of a variable you are interested in.
In this example, the first line matches './a.out (?P<x>.*)', so 
at this point, the system records the value of 'x' as '3'.

--row REGEXP is similar to --exp, but in addition, it emits a single
row that has specified column values.  In this example, the second
line matches 'running time: (?P<runtime>.*) sec', so at this point
a row of two columns, x and runtime, is generated, whose values are
x=3 and runtime=32.4.  This repeats until the end of file.

This semantics is particularly useful to parse a text log having a
hierarchical structure.  When you run benchmarks, you typically write
a shell loop that looks like:

 for x in 1 2  do
   echo "---- x=${x} ----"
   for y in a b do
     echo "  ---- y=${x} ----"
     ./your_program ${x} ${y}
   done
 done

./your_program will produce results such as "running time: 12.3 sec".
So the entire output will look like:

---- x=1 ----
  ---- y=a ----
    running time: 12.3 sec
  ---- y=b ----
    running time: 45.6 sec
---- x=2 ----
  ---- y=a ----
    running time: 78.9 sec
  ---- y=b ----
    running time: 99.9 sec

Assuming the above is writte in exp.log, the following command line
suffices to create the database you want.

txt2sql a.db \
  --table result \
  --exp '---- x=(?P<x>.*) ----' \
  --exp '---- y=(?P<y>.*) ----' \
  --row 'running time: (?P<runtime>.*) sec' \
  --file exp.log

If dbfile does not exist, it will be created.  If the table specified
by --table does not exist in the database, it will be created.  If the
table already exists, found data will be added to the database.  If
the schema does not match, an error is signaled.  If you like to
recreate the table, add --drop before the files.  So the
following is typical.

txt2sql a.db \
  --table result --drop \
  --exp '---- x=(?P<x>.*) ----' \
  --exp '---- y=(?P<y>.*) ----' \
  --row 'running time: (?P<runtime>.*) sec' \
  --file exp.log

You may specify as many --file FILENAME options.  Actually, --file
can be omitted.  So, you may convert many text logs into a single
database file by something like

txt2sql a.db \
  --table result --drop \
  --exp '---- x=(?P<x>.*) ----' \
  --exp '---- y=(?P<y>.*) ----' \
  --row 'running time: (?P<runtime>.*) sec' \
  result_dir/*.txt


"""
    Es(help_string)

def process_commands(db_cur, args):
    """
    process commands
    """
    global dbg
    drop_first = 0
    dropped = set()             # tables dropped since the last --drop
    table_name = DEFAULT_TABLE
    tables = {}
    columns = []
    column_vals = {}
    ctxt_regexps = []
    row_regexps = []
    txt_file = ""

    def load(txt_file):
        # --drop takes effect here, when the table to write to is known.
        # drop a table only once, or we lose files loaded into it so far
        if drop_first and table_name not in dropped:
            drop_table(db_cur, table_name, tables)
            dropped.add(table_name)
        process_file(db_cur, txt_file, ctxt_regexps, row_regexps,
                     table_name, tables, columns, column_vals)

    n_args = len(args)
    i = 0
    while i < n_args:
        arg = args[i]
        if dbg >= 2:
            Es("processing args[%d] = %s\n" % (i, arg))
        i = i + 1
        if arg == "--table":
            # specify table name
            table_name = args[i]
            i = i + 1
        elif arg == "--drop":
            # drop tables right before writing to them (see load)
            drop_first = 1
            dropped.clear()
        elif arg == "--verbosity":
            # specify table name
            dbg = safe_atoi(args[i])
            if dbg is None:
                Es("error: wrong arg to --verbosity (%s), must be an integer\n"
                   % args[i])
                return -1
            i = i + 1
        elif arg == "--file":
            # specify txt file name to import
            txt_file = args[i]
            i = i + 1
            load(txt_file)
        elif arg in ["--exp", "-e"]:
            # specify regexp that indicates context
            regexp = safe_re_compile(args[i])
            if regexp is None:
                return -1
            ctxt_regexps.append((args[i], regexp, [0])) # counter
            i = i + 1
        elif arg in ["--row", "-r"]:
            # specify regexp that indicates context
            regexp = safe_re_compile(args[i])
            if regexp is None:
                return -1
            row_regexps.append((args[i], regexp, [0]))
            i = i + 1
        else:
            # either x=y type or filename
            match = COLUMN_VAL_PAT.match(arg)
            if match:
                column = match.group(1)
                val = interpret(column, match.group(3))
                set_column(column, val, columns, column_vals)
            else:
                txt_file = arg
                load(txt_file)
    # no --file given, read stdin
    if txt_file == "":
        Es("reading data from stdin ...\n")
        load(txt_file)
    for regexp_s, regexp, col in ctxt_regexps:
        if col[0] == 0:
            Es("warning : never matched regexp '%s'\n" % regexp_s)
    for regexp_s, regexp, col in row_regexps:
        if col[0] == 0:
            Es("warning : never matched row regexp '%s'\n" % regexp_s)
    return 0

def main():
    """
    main
    """
    if len(sys.argv) < 2:
        Es(r"""usage:
  txt2sql db_file arg arg arg ...
Each arg is one of --exp REGEXP, --row REGEXP, --table TABLE, --file FILE, and --drop.
Run 'txt2sql --help' to see more help.
  --verbosity {0,1,2}
""")
        return 1
    if sys.argv[1] == "--help":
        show_help()
    else:
        db_sqlite = sys.argv[1]
        args = sys.argv[2:]
        conn = sqlite3.connect(db_sqlite)
        db_cur = conn.cursor()
        status = process_commands(db_cur, args)
        conn.commit()
        if status != 0:
            return 1
    return 0

if __name__ == "__main__":
    sys.exit(main())
