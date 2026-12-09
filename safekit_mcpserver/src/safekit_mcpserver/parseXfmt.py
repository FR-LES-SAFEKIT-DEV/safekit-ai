# @(#) $RCSfile: parseXfmt.py,v $ $Revision: 1.3 $ $Date: 2021/11/03 08:50:37 $ Copyright 2026 Eviden
def parseXfmt(str):

    str = str.replace("\\","")

    parse = str.split("%")
    parsexfmt = []

    for word in parse:
        # print(word)

        str_temp = ""
        for typeface in word:
            if typeface == ' ' or typeface =='\\':
                break

            elif typeface == 'd' or typeface == 'f':
                str_temp += typeface
                break
            elif typeface == 'x':
                str_temp += (typeface)
                break

            else:
                str_temp += typeface

        parsexfmt.append(str_temp)
    del parsexfmt[0]

    return parsexfmt

str="\n"

