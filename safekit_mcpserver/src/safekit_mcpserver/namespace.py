# @(#) $RCSfile: namespace.py,v $ $Revision: 1.8 $ $Date: 2021/11/03 08:50:37 $ Copyright 2026 Eviden
import re
import time
import os
import logging

logger = logging.getLogger(__name__)

class composant:
    def __init__(self):
        self.text = ""
        # the text of an element is all the lines which are under the first one(the first one is for example:
        # 000000F258F91430  valid=1 remote_fh_generation=1 local_fh_valid=1 name=readme.txt mode=6 local_fh={len=c data=307d53362e36020000000700} remote_fh={len=c data=857889e6e312020000000800} parent_fh={len=c data=307d53367735020000000500}
        # it means that all the lines are taken until a new line has been found
        self.name = ""
        self.local_fh = ""
        self.parent_fh = ""
        self.path = "" # pseudo root path since root path name may be truncated
        self.rootpath = "" # real root path
        self.nb_slashs = 0 # the depth of the path

beginning = ""
max = 0
# replicated directories counter
repdircount = 1
# dic_fhcache: dictionary of all fhcache index with local_fh
dic_fhcache = {}
# dic_repdir : dictionary of all replicated directories
#  dic_repdir["repdir1"] = dictionary of children indexed on the depth
#                           children[2] = elt1, elt2, ..
#                           children[3] = elt3, etc
dic_repdir = {}

def recuperation_donnee(text):
    """
    retrieve the interesting datas for each element contained in text
    :param text: nfsbox contents (string format)
    :return: list of elements (composant object)
    """
    global beginning
    global dic_fhcache
    tab = []
    index = 0
    regex = r"(^[0-9]|[A-F]{16})"
    j = 0
    start = True
    list_files_informations = []
    try :
        while not re.match(regex, text[j]):
            beginning += text[j]
            j = j + 1
    except:
        return -1 # format problem, do not find the string regex
    comp = composant()
    ind = 0
    lentext = len(text)
    while j<lentext:
        while j < lentext and not re.match(regex,text[j]):
            j = j + 1
        if j >= lentext:
            break
        if re.match(regex,text[j]):
            comp.text = text[j]
            j = j + 1

            while j < lentext:
                foo = text[j]
                if foo.startswith((' ', '\t')):
                    comp.text = comp.text + foo
                    j = j + 1
                else:
                    break

        element_tab = comp.text.split(' ')
        element = 0
        while element < len(element_tab):

            if element_tab[element].startswith("name="):
                temp = element_tab[element].split('=')
                # allow to get a list with 2 elements, the first one is "name" and the second one is the value of the
                # name. For example :  ['name','example.exe'] if it were name=example.exe
                comp.name = temp[1]
                element += 1
                # but name may contain space. Next element is name component if != mode
                while element < len(element_tab) and not element_tab[element].startswith("mode="):
                    comp.name += " " + element_tab[element]
                    element += 1


            if element_tab[element].startswith("local_fh="):
                element += 1
                # indeed, we have split in function of the space. Thus, the format
                # of the tab is the following one : [...,'local_fh={len=c', 'data=307d53362e36020000000700}',...].
                # So, to get back data value, element has to be increment element of 1 when the element starting with
                # "local_fh" has been found
                temp = element_tab[element].split('=')
                comp.local_fh = temp[1][:-1]  # [:-1] allows to not take the last character which is a }

            if element_tab[element].startswith("parent_fh="):
                element += 1
                temp = element_tab[element].split('=')
                tempindex=temp[1].index("}")
                comp.parent_fh = temp[1][0:tempindex]
                break
            element += 1
        list_files_informations.append(comp)
        # add in dic_fhcache
        dic_fhcache[comp.local_fh] = comp
        comp = composant()

    return list_files_informations


def recursivite(element, dic_files_informations):
    """
    allow the first recursivite_call
    """
    global repdircount

    if (element.parent_fh == ""):
        element.path = "/repdir" + str(repdircount)
        repdircount = repdircount + 1
        element.rootpath=element.name
        dic_repdir[element.path] = {}
    else:
        parent = dic_files_informations.get(element.parent_fh)
        recursivite_annexe(parent, dic_files_informations,[element])

def recursivite_annexe(element, dic_files_informations, element_enfant):
    r"""
    Each element has a local_fh, parent_fh, and a name (for example : file.exe or C:\).
    The parent_fh corresponds to the parent directory of the element.
    The goal is to determine the full path for an element by building recursively the path.

    :param element: element for which the full path is searched
    :param dic_files_informations: dictionary of all elements
    :param element_enfant: list of elements which has already been processed in previous recursive calls.
    """

    global repdircount

    if (element.parent_fh == ""):
        if element.path == "":
            element.path = "/repdir" + str(repdircount)
            repdircount = repdircount + 1
            element.rootpath = element.name
            dic_repdir[element.path] = {}

        temp = element.path
        for j in range(1,len(element_enfant)+1):
            length = len(element_enfant)
            element_enfant[length-j].path = temp + '/' + element_enfant[length-j].name
            temp += "/" + element_enfant[length-j].name

    elif (element.path != ""):
        temp = element.path
        for j in range(1,len(element_enfant)+1):
            length = len(element_enfant)
            element_enfant[length - j].path = temp + '/' + element_enfant[length - j].name
            temp += "/" + element_enfant[length - j].name

    else:
        element_enfant.append(element)
        recursivite_annexe(dic_files_informations.get(element.parent_fh), dic_files_informations, element_enfant)

def nb_slash(str):
    """
    :param str:string
    :return: the slash number contained in this string. It allows to know the depth level of a path
    """
    global max
    rootname = str
    result = 0

    i = 0
    while i < len(str):
        if str[i] == '\\' or str[i] == '/':
            result += 1
            if (result == 2): rootname = str[0:i]
        i += 1

    if result > max:
        max = result
    return result, rootname


def main(fi_path, target_path):
    """
    :param fi_path: take the path of a nfsbox
    write in a *nfsbox_*_result.txt the equivalent file while building the associated path for each element
    and rank them in a increasing way in function of the depth of the path
    """
    global beginning
    global max
    global repdircount
    global dic_fhcache
    global dic_repdir
    beginning = ""
    max = 0
    repdircount = 1
    dic_fhcache = {}
    dic_repdir = {}

    if os.path.exists(target_path):
        logger.warning(f"{target_path} already exists")
        return

    with open(fi_path, "r", encoding="utf-8", newline="") as fi:
        text = fi.readlines()

    tab = recuperation_donnee(text)
    if tab == -1:
        logger.warning(f"empty namespace in {fi_path}")
        return

    for i in dic_fhcache.values():
        if i.path == "":
            recursivite(i, dic_fhcache)
        i.nb_slashs, rootname = nb_slash(i.path)
        if not rootname in dic_repdir:
            dic_repdir[rootname] = {}
        if not str(i.nb_slashs) in dic_repdir[rootname]:
            dic_repdir[rootname][str(i.nb_slashs)] = []
        dic_repdir[rootname][str(i.nb_slashs)].append(i)

    with open(target_path, "w", encoding="utf-8", newline="") as fi:
        fi.write(beginning)
        for rootname in dic_repdir:
            fi.write("\n**********\n")
            for i in range(1,max + 1):
                if not str(i) in dic_repdir[rootname]:
                    break
                depth = dic_repdir[rootname][str(i)]
                for children in depth:
                    if i == 1:
                        pseudopath = children.path
                        realpath = children.rootpath
                        fi.write("\n" + children.path + " = "  + children.rootpath + "\tdepth=" + str(children.nb_slashs) + "\n" + children.text + "\n")
                    else:
                        fi.write("\n" + children.path.replace(pseudopath,realpath) + "\tdepth=" + str(children.nb_slashs) + "\n" + children.text + "\n")

    try:
        # set date
        date_time = os.path.getmtime(fi_path)
        os.utime(target_path, (date_time, date_time))
    except:
        pass
    

