#!/usr/bin/python3

"""
xlsx2sql
"""

import re
import sqlite3
import sys

try:
    import openpyxl
except ImportError:
    openpyxl = None

dbg = 1

# usage example:
#
#   xlsx2sql a.db --table foo 'x=$1' 'y=$3' 'z=$8' --file a.xlsx
#
#
# xlsx2sql --- convert csv files into sqlite3 table
#
# syntax:
#  xlsx2sql database arg arg arg ...
#
# Each arg is either:
#
# (1) --table tablename
# (2) column=val   (e.g., x=$3 means the 3rd column becomes field x)
# (3) filename
#
#


def Es(msg):
    """
    write s to stderr
    """
    sys.stderr.write(msg)
    sys.stderr.flush()

def interpret(cell_value):
    """
    make a string sqlite3 value
    """
    if isinstance(cell_value, type("")) and cell_value[:1] == "$":
        try:
            return [int(cell_value[1:])]
        except ValueError:
            pass
        return [cell_value[1:]]
    return cell_value

def sql(db_cur, cmd, values=()):
    """
    execute sql statement cmd
    """
    if dbg >= 2:
        Es("%s; %s\n" % (cmd, values))
    db_cur.execute(cmd, values)

def process_file(db_cur, xlsx_file, sheet_name, table_name, tables,
                 columns, column_values, skip):
    """
    db_cur       : db_currsor object
    xlsx_file : csv filename
    table_name : table name
    columns : list of column names
    column_values : column name -> [ number ] or
    """
    if table_name not in tables:
        sql(db_cur, ("create table if not exists %s (%s)"
                     % (table_name, ",".join(columns))))
    sql(db_cur,
        'select count(*) from %s where file="%s"'
        % (table_name, xlsx_file))
    (n_files,) = db_cur.fetchone()
    if n_files > 0:
        Es("%s already loaded\n" % xlsx_file)
        return
    wkbk = openpyxl.load_workbook(filename=xlsx_file)
    values_placeholder = []
    value_indices = []
    for col in columns:
        if isinstance(column_values[col], type([])): # types.ListType
            [idx] = column_values[col]
            value_indices.append(idx)
            values_placeholder.append("?")
        else:
            values_placeholder.append(repr(column_values[col]))
    cmd = ("insert or replace into %s (%s) values (%s)"
           % (table_name, ",".join(columns), ",".join(values_placeholder)))
    line_no = 0
    if sheet_name is None:
        wksh = wkbk.worksheets[0]
    else:
        wksh = wkbk[sheet_name]
    for row in wksh.rows:
        line_no = line_no + 1
        if line_no <= skip:
            continue
        fields = {"line" : line_no, "file" : xlsx_file}
        for i, cell in enumerate(row):
            fields[i + 1] = cell.value
        values = tuple([interpret(fields.get(idx)) for idx in value_indices])
        sql(db_cur, cmd, values)

def process_commands(db_cur, args):
    """
    process commands in arguments
    """
    # x=y x:=y
    column_val_pat = re.compile("([^:=]+)(:?=)(.*)")
    columns = ["file", "line"]
    column_values = {"file" : ["file"], "line" : ["line"]}
    tables = {}                 # table names that we have seen
    table_name = None
    sheet_name = None
    skip = 0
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
        elif arg == "--skip":
            # specify table name
            skip = int(args[i])
            i = i + 1
        elif arg == "--file":
            # specify csv file name to import
            xlsx_file = args[i]
            i = i + 1
            process_file(db_cur, xlsx_file, sheet_name, table_name, tables,
                         columns, column_values, skip)
            #columns = ["file", "line"]
            #column_values = {"file" : ["file"], "line" : ["line"]}
        else:
            # either x=y type or filename
            match = column_val_pat.match(arg)
            if match:
                column = match.group(1)
                val = interpret(match.group(3))
                if column not in column_values:
                    columns.append(column)
                column_values[column] = val
            else:
                xlsx_file = arg
                process_file(db_cur, xlsx_file, sheet_name,
                             table_name, tables,
                             columns, column_values, skip)
                # columns = ["file", "line"]
                # column_values = {"file" : ["file"], "line" : ["line"]}

def main():
    """
    main
    """
    if len(sys.argv) < 2:
        Es("usage: xlsx2sql db_file arg arg arg ...\n")
        return 1
    if openpyxl is None:
        Es("error: xlsx2sql needs openpyxl; run pip install openpyxl\n")
        return 1
    db_sqlite = sys.argv[1]
    args = sys.argv[2:]
    conn = sqlite3.connect(db_sqlite)
    db_cur = conn.cursor()
    process_commands(db_cur, args)
    conn.commit()
    return 0

if __name__ == "__main__":
    sys.exit(main())
