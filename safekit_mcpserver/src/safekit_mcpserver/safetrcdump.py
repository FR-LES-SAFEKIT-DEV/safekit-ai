# @(#) $RCSfile: safetrcdump.py,v $ $Revision: 1.6 $ $Date: 2021/11/03 08:50:37 $ Copyright 2026 Eviden
from ctypes import *
import math
import struct
import datetime
import os
import time
import logging
from safekit_mcpserver import parseXfmt, filetimes

logger = logging.getLogger(__name__)


# ULARGE_INTEGER Structure
class split_ularge(Structure):
    _fields_ = [("LowPart", c_uint),
                ("HighPart", c_uint)]



class ULARGE_INTEGER(Union):
    _fields_ = [("split", split_ularge),
                ("quadPart", c_ulonglong)]

class split_large(Structure):
    _fields_ = [("LowPart", c_int),
                ("HighPart", c_int)]



class LARGE_INTEGER(Union):
    _fields_ = [("split", split_large),
                ("quadPart", c_longlong)]


# structure definition for windows :
class filetime_windows(Structure):
    _fields_ = [("lowDword", c_uint),
                ("highDword", c_uint)]

class filetime_windows_extended(Union):
    _fields_ = [("filetime_windows", filetime_windows),
     ("quadPart", c_ulonglong)]

class slot_windows_t(Structure):
    _fields_ = [("timestamp", filetime_windows),
                ("threadid", c_longlong),
                ("id0", c_int),
                ("id1", c_int),
                ("id2", c_int)]


class firstSlot_windows_t(Structure):
    _fields_ = [("timestamp", filetime_windows),
                ("threadid", c_longlong),
                ("id0", c_int),
                ("id1", c_int),
                ("next", c_uint)]


class argnext_windows(Union):
    _fields_ = [("next", c_uint),
                ("id2", c_uint)]


class extSlot_windows_t(Structure):
    _fields_ = [("extSlot0", c_int),
                ("extSlot1", c_int),
                ("extSlot2", c_int),
                ("extSlot3", c_int),
                ("extSlot4", c_int),
                ("argnext", argnext_windows)]


class raw_windows_t(Structure):
    _fields_ = [("r0", c_int),
                ("r1", c_int),
                ("r2", c_int),
                ("r3", c_int),
                ("r4", c_int),
                ("r5", c_int),
                ("r6", c_int),
                ("r7", c_int),
                ("r8", c_int),
                ("r9", c_int)]


class unionSlot_windows(Union):
    _fields_ = [("slot", slot_windows_t),
                ("firstSlot", firstSlot_windows_t),
                ("extSlot", extSlot_windows_t),
                ]


class traceSlot_windows_t(Structure):
    _fields_ = [("type", c_int),
                ("slot_u", unionSlot_windows)]


class traceSlotExtended_windows_t(Union):
    _fields_ = [("traceslot", traceSlot_windows_t),
                ("raw", raw_windows_t)
                ]


# structure definition for linux
class filetime_linux(Structure):
    _fields_ = [("lowDword", c_ulonglong),
                ("highDword", c_ulonglong)]


class slot_linux_t(Structure):
    _fields_ = [("timestamp", filetime_linux),
                ("threadid", c_longlong),
                ("id0", c_int),
                ("id1", c_int),
                ("id2", c_int)]


class firstSlot_linux_t(Structure):
    _fields_ = [("timestamp", filetime_linux),
                ("threadid", c_longlong),
                ("id0", c_int),
                ("id1", c_int),
                ("next", c_ulonglong)]


class argnext_linux(Union):
    _fields_ = [("next", c_ulonglong),
                ("id2", c_uint)]


class extSlot_linux_t(Structure):
    _fields_ = [("extSlot0", c_int),
                ("extSlot1", c_int),
                ("extSlot2", c_int),
                ("extSlot3", c_int),
                ("extSlot4", c_int),
                ("argnext", argnext_linux)]


class raw_linux_t(Structure):
    _fields_ = [("r0", c_int),
                ("r1", c_int),
                ("r2", c_int),
                ("r3", c_int),
                ("r4", c_int),
                ("r5", c_int),
                ("r6", c_int),
                ("r7", c_int),
                ("r8", c_int),
                ("r9", c_int),
                ("r10", c_int),
                ("r11", c_int)]


class unionSlot_linux(Union):
    _fields_ = [("slot", slot_linux_t),
                ("firstSlot", firstSlot_linux_t),
                ("extSlot", extSlot_linux_t),
                ]


class traceSlot_linux_t(Structure):
    _fields_ = [("type", c_int),
                ("slot_u", unionSlot_linux)]


class traceSlotExtended_linux_t(Union):
    _fields_ = [("traceslot", traceSlot_linux_t),
                ("raw", raw_linux_t)
                ]


def test():
    data = open("c:/users/a670588/snapshot/safetrcdump/safetrcdump/nfsbox.trc", 'rb').read()
    (idxfmt, nbslots, traceIdx) = struct.unpack("iLL", data[:12])

    logger.debug(idxfmt)
    logger.debug(nbslots)
    logger.debug(traceIdx)
    logger.debug(f"---------  dumping safeKit trace [curidx= {traceIdx}  TRACESLOTS= {nbslots - 1} ]")


def usage():
    logger.info("usage: safetrcdump [-v] <input file name> <output file name>")
    logger.info("   example : safetrcdump nfsbox.trc nfsboxtrace.txt")


# static  LARGE_INTEGER  perfCounterFreq;

class traceFormat_t():
    def __init__(self, type, nbargs, szfmt, fmt):
        self.type = type
        self.nbargs = nbargs
        self.szfmt = szfmt
        self.fmt = fmt


def NFPRINTF(xfmt, parms, fo):

    tab = parseXfmt.parseXfmt(xfmt.fmt)


    def convert(index):
        j=0
        if (xfmt.fmt.find("scope_id") != -1):
            j = j + 1
        if (not tab[index].find("x") != -1) and (not tab[index].find("u") != -1):
            # print ("index ",index )
            return parms[index]
        else:
            # print ("c_uint(parms[index]).value ", c_uint(parms[index]).value)
            return c_uint(parms[index]).value
    nbargs = len(tab)
    if nbargs == 0:
        fo.write(xfmt.fmt)
        return

    if nbargs == 1:
        fo.write(xfmt.fmt % (convert(0)))
        return

    if nbargs == 2:
        fo.write(xfmt.fmt % (convert(0), convert(1)))
        return

    if nbargs == 3:
        fo.write(xfmt.fmt % (convert(0), convert(1), convert(2)))
        return

    if nbargs == 4:
        fo.write(xfmt.fmt % (convert(0), convert(1), convert(2), convert(3)))
        return

    if nbargs == 5:
        fo.write(xfmt.fmt % (convert(0), convert(1), convert(2), convert(3), convert(4)))
        return

    if nbargs == 6:
        fo.write(xfmt.fmt % (convert(0), convert(1), convert(2), convert(3), convert(4), convert(5)))
        return

    if nbargs == 7:
        fo.write(xfmt.fmt % (convert(0), convert(1), convert(2), convert(3), convert(4), convert(5)
                             , convert(6)))
        return

    if nbargs == 8:
        fo.write(xfmt.fmt % (convert(0), convert(1), convert(2), convert(3), convert(4), convert(5)
                             , convert(6), convert(7)))
        return

    if nbargs == 9:
        fo.write(xfmt.fmt % (convert(0), convert(1), convert(2), convert(3), convert(4), convert(5)
                             , convert(6), convert(7), convert(8)))
        return

    if nbargs == 10:
        fo.write(xfmt.fmt % (convert(0), convert(1), convert(2), convert(3), convert(4), convert(5)
                             , convert(6), convert(7), convert(8), convert(9)))
        return

    if nbargs == 11:
        fo.write(xfmt.fmt % (convert(0), convert(1), convert(2), convert(3), convert(4), convert(5)
                             , convert(6), convert(7), convert(8), convert(9), convert(10)))
        return

    if nbargs == 12:
        fo.write(xfmt.fmt % (convert(0), convert(1), convert(2), convert(3), convert(4), convert(5)
                             , convert(6), convert(7), convert(8), convert(9), convert(10), convert(11)))
        return

    if nbargs == 13:
        fo.write(xfmt.fmt % (convert(0), convert(1), convert(2), convert(3), convert(4), convert(5)
                             , convert(6), convert(7), convert(8),
                             convert(9), convert(10), convert(11), convert(12)))
        return

    if nbargs == 14:
        fo.write(xfmt.fmt % (convert(0), convert(1), convert(2), convert(3), convert(4), convert(5)
                             , convert(6), convert(7), convert(8),
                             convert(9), convert(10), convert(11), convert(12), convert(13)))
        return

    if nbargs == 15:
        fo.write(xfmt.fmt % (convert(0), convert(1), convert(2), convert(3), convert(4), convert(5)
                             , convert(6), convert(7), convert(8),
                             convert(9), convert(10), convert(11), convert(12), convert(13), convert(14)))
        return

    if nbargs == 16:
        fo.write(xfmt.fmt % (convert(0), convert(1), convert(2), convert(3), convert(4), convert(5)
                             , convert(6), convert(7), convert(8), convert(9), convert(10),
                             convert(11), convert(12), convert(13), convert(14), convert(15)))
        return

    else:
        fo.write("Too much parameters\n")


class TraceDumper:

    EXTSLOT = 0x80000000
    MAXTRCPARAMS = 24

    def __init__(self, os_server):
        if os_server != "windows" and os_server != "linux":
            raise StopTraceExtraction(
                "\tError safetrcdump: bad os type " + os_server + " (linux | windows)")
        self.os_name = os_server
        self.NbSlots = 20000
        self.traceIdx = 0
        self.size_of_int = 4
        self.size_of_unsigned_long = 4
        self.trace_buffer = []
        self.usePerfCounter = 0
        self.perfCounterFreq = ULARGE_INTEGER()
        self.startcount = ULARGE_INTEGER()
        self.firsttime = 1
        self.pdt = ULARGE_INTEGER()

    def read_trace(self, fi):
        data = fi.read()
        if self.os_name == "linux":
            self.size_of_unsigned_long = 8
        else:
            self.startcount = ULARGE_INTEGER()
            self.usePerfCounter = 0
            self.perfCounterFreq = ULARGE_INTEGER()
        i = 0
        # idxfmt = number of entries in trcfmt
        idxfmt = struct.unpack("i", data[i:i + self.size_of_int])[0]
        i = i + self.size_of_int
        # in the case of Linux, regarding that a long is coded on 8 Bytes and the size of a long according to the
        # unpack function which is 4 Bytes, 2 unpack function longs have to be read. However, only the first four
        # are significant.
        if os.name != "posix": # if the running machine is windows
            nbslots1 = struct.unpack("L", data[i:i + self.size_of_int])[0]
            # NbSlots = number of entries in traceBuffer
            self.NbSlots = nbslots1 - 1
            i = i + self.size_of_unsigned_long
            self.traceIdx = struct.unpack("L", data[i:i + self.size_of_int])[0]
            i = i + self.size_of_unsigned_long
        else:
            nbslots1 = struct.unpack("i", data[i:i + self.size_of_int])[0]
            # NbSlots = number of entries in traceBuffer
            self.NbSlots = nbslots1 - 1
            i = i + self.size_of_unsigned_long
            self.traceIdx = struct.unpack("i", data[i:i + self.size_of_int])[0]
            i = i + self.size_of_unsigned_long
        trcfmt = []

        for j in range(idxfmt):
            type = struct.unpack("i", data[i:i + self.size_of_int])[0]
            i = i + self.size_of_int
            nbargs = struct.unpack("i", data[i:i + self.size_of_int])[0]
            i = i + self.size_of_int
            szfmt = struct.unpack("i", data[i:i + self.size_of_int])[0]
            i = i + self.size_of_int
            if (szfmt):
                fmt_temp = data[i:i + szfmt - 1]
                fmt = fmt_temp.decode()
                fmt = fmt.replace("%p", "%x")
                i = i + szfmt
            else:
                fmt = ""
                logger.debug(f"readTrace: trcfmt[{j}] type={type} null fmt")

            trc = traceFormat_t(type, nbargs, szfmt, fmt)
            trcfmt.append(trc)
        trcfmt.append(traceFormat_t(0, 0, 0, ""))

        for ui in range(self.NbSlots + 1):
            if self.os_name == "windows":
                trs = traceSlotExtended_windows_t()
                trs.raw.r0, trs.raw.r1, trs.raw.r2, trs.raw.r3, trs.raw.r4, trs.raw.r5, trs.raw.r6, trs.raw.r7, trs.raw.r8, trs.raw.r9 \
                    = struct.unpack("IIIIIIIIII", data[i:i + self.size_of_int * 10])
                i = i + self.size_of_int * 10

            else:
                trs = traceSlotExtended_linux_t()
                trs.raw.r0, trs.raw.r1, trs.raw.r2, trs.raw.r3, trs.raw.r4, trs.raw.r5, trs.raw.r6, trs.raw.r7, trs.raw.r8, trs.raw.r9, trs.raw.r10, trs.raw.r11 \
                    = struct.unpack("IIIIIIIIIIII", data[i:i + self.size_of_int * 12])
                i = i + self.size_of_int * 12

            self.trace_buffer.append(trs)


        if self.os_name=="windows":
            if self.trace_buffer[self.NbSlots].traceslot.type == 0x0ffffff0:
                self.startcount.split.LowPart = self.trace_buffer[self.NbSlots].traceslot.slot_u.extSlot.extSlot2
                self.startcount.split.HighPart = self.trace_buffer[self.NbSlots].traceslot.slot_u.extSlot.extSlot3
                self.perfCounterFreq.split.LowPart = self.trace_buffer[self.NbSlots].traceslot.slot_u.extSlot.extSlot4
                self.usePerfCounter = 2
            elif self.trace_buffer[self.NbSlots].traceslot.type == 0x01d01d1:
                self.usePerfCounter = 0
        return trcfmt

    def isCurrent(self, idx, curIdx):
        if idx == curIdx % self.NbSlots:
            return '*'
        else:
            return ' '

    def dumpTraceHeader(self, fo, jet_lag):
        if (self.os_name.find("windows")!=-1):
            starttime = self.trace_buffer[self.NbSlots].traceslot.slot_u.slot.timestamp
            starttime_extended = filetime_windows_extended()
            starttime_extended.filetime_windows.lowDword = starttime.lowDword
            starttime_extended.filetime_windows.highDword = starttime.highDword
            result = filetimes.filetime_to_dt(starttime_extended.quadPart)
            fo.write("\nstarttime = ")
            fo.write(str(result))
            fo.write("  perfcounterFreq=%d startcount=%d\n" % (self.perfCounterFreq.quadPart, self.startcount.quadPart))
            fo.write("jet lag = ")
            one_hour = 36000000000
            fo.write(str(jet_lag//one_hour))
            fo.write("\n")
            return
        fo.write("\nNot using perf counter\n")
        fo.write("GMT = ")
        one_hour = 36000000000
        fo.write(str(jet_lag//one_hour))
        fo.write("\n")

    def formatTime(self, ft, tbuff, detail, slot, jet_lag):
        """
        jet_lag has to be put into a filetime form. Indeed, it will ba added to other filetimes in order to take into account
        the jet lag and have a timezone date instead of utc time
        """
        if self.os_name == "windows":
            timestampval = ''
            systime = filetimes.datetime
            if self.usePerfCounter:
                starttime = self.trace_buffer[self.NbSlots].traceslot.slot_u.slot.timestamp
                eventtime = filetime_windows()  # filetime_WINDOWS    because this is if os = windows
                elapseinftunits = ULARGE_INTEGER()
                off = ULARGE_INTEGER()
                ct = ULARGE_INTEGER()
                st = ULARGE_INTEGER()
                tdt = LARGE_INTEGER()

                ct.split.LowPart = ft.lowDword
                ct.split.HighPart = ft.highDword

                st.split.LowPart = starttime.lowDword
                st.split.HighPart = starttime.highDword

                if self.firsttime:
                    self.pdt.quadPart = ct.quadPart
                    self.firsttime = 0

                off.quadPart = ct.quadPart - self.startcount.quadPart

                tdt.quadPart = ct.quadPart - self.pdt.quadPart

                self.pdt.quadPart = ct.quadPart

                deltat = (tdt.quadPart * 1000000.) / (self.perfCounterFreq.quadPart * 1.)

                temp = c_ulonglong(math.floor(((off.quadPart * 1.) / (self.perfCounterFreq.quadPart * 1.)) * 1.E7))
                elapseinftunits.quadPart = temp

                ct.quadPart = st.quadPart + elapseinftunits.quadPart

                if detail == 1:
                    timestampval = ("%d (%d %Id)\n" % (ct.quadPart, off.quadPart, elapseinftunits.quadPart))
                #eventtime.lowDword = ct.split.LowPart
                #eventtime.highDword = ct.split.HighPart
                #puissance32 = 4294967296
                # result_eventtime = (eventtime.highDword * puissance32 + eventtime.lowDword )
                eventtime_extended = filetime_windows_extended()
                eventtime_extended.filetime_windows.lowDword = ct.split.LowPart
                eventtime_extended.filetime_windows.highDword = ct.split.HighPart
                systime = filetimes.filetime_to_dt(eventtime_extended.quadPart + jet_lag)

                if detail == 2:
                    timestampval = ("%d/%d/%d [elapse=%d ticks]\n" % (systime.year, systime.month, systime.day, off.quadPart))

            else:
                ft = slot.traceslot.slot_u.slot.timestamp
                ft_extended = filetime_windows_extended()
                ft_extended.filetime_windows.lowDword = ft.lowDword
                ft_extended.filetime_windows.highDword = ft.highDword
                filetimes.filetime_to_dt(ft_extended.quadPart) + jet_lag
                timestampval=""
                if detail == 1:
                    timestampval = ("%d/%d " % (ft.highDword, ft.lowDword))
                if detail == 2:
                    timestampval = ("%d/%d/%d\n" % (systime.year, systime.month, systime.day))

            #tbuff = ("%s%02d:%02d:%02d:%-5d (%9.3f uS)" % (timestampval, systime.hour, systime.minute, systime.second,
            #                                               systime.microsecond / 1000., deltat))
            tbuff = ("%s%s (%9.3f uS)" % (timestampval, str(systime), deltat))


        else: #if the os is linux
            timestampval = ""
            tmdate = datetime.datetime.fromtimestamp(int(ft.lowDword))
            strdate = ('%02d:%02d:%02d' % (tmdate.hour,tmdate.minute, tmdate.second))
            strdate = strdate + ( ':%03d' % (int(ft.highDword)/1000))

            # if detail == 2:

            timestampval = ("%d/%d/%d\n" % (tmdate.year, tmdate.month, tmdate.day))
            date = datetime.datetime.strptime(timestampval + strdate, "%Y/%m/%d\n%H:%M:%S:%f")
            if timestampval != "":
                date = datetime.datetime.strptime(timestampval + strdate, "%Y/%m/%d\n%H:%M:%S:%f")
            else:
                date = datetime.datetime.strptime(strdate, "%H:%M:%S:%f")

            temp = filetimes.dt_to_filetime(date) + jet_lag
            tbuff = str(filetimes.filetime_to_dt(temp))

        return tbuff

    def dumpTrace(self, trcfmt, fo, detail, determine_jet_lag_bool, jet_lag):
        # if determine_jet_lag_bool is true, it means that safetrcdump has been called by snaptool in order to determine
        # the jet_lag. Consequently, the goal is to read only one date, which will be "compare" to the date contained in
        # the dump_YYYY_mm_dd_HH_MM_SS folder name

        prevThread = 0
        curidx = self.traceIdx
        fo.write("---------  dumping safeKit trace [curidx= {!r} TRACESLOTS= {!r}]".format(curidx, self.NbSlots) + "\n")
        self.dumpTraceHeader(fo,jet_lag)

        if detail:
            for idx in trcfmt:
                fo.write("id =" + trcfmt[idx].type + " npar =" + trcfmt[idx].nbargs + " fmt " + trcfmt[idx].fmt)
        fo.write("\n\n")
        idxadd = 0
        while idxadd <= self.NbSlots:
            if self.isCurrent(idxadd,curidx)=='*':
                break
            idxadd += 1
        if idxadd==self.NbSlots or self.trace_buffer[idxadd+1].traceslot.type == 0:
            idxadd = 0

        for idxtemp in range(1, self.NbSlots+1):
            idx = idxtemp +idxadd
            indexslot=(idx % self.NbSlots)

            bool=indexslot == idxadd and idxtemp != 1
            if (indexslot == idxadd and idxtemp != 1):
                slot = self.trace_buffer[0]
            else:
                if idx >= self.NbSlots:
                    slot = self.trace_buffer[indexslot+1]
                else:
                    slot = self.trace_buffer[indexslot]

            if slot.traceslot.type == 0 and idxadd==0:
                break # dump is not circular

            if slot.traceslot.type == 0:
                continue # may found empty slot but must treat the 1st slot

            if c_uint(slot.traceslot.type).value == self.EXTSLOT:
                continue

            systime = []
            systime = self.formatTime(slot.traceslot.slot_u.slot.timestamp, systime, 2 if idx == 1 else detail, slot, jet_lag)
            if determine_jet_lag_bool:
                return systime

            if (slot.traceslot.slot_u.slot.threadid != prevThread):
                fo.write("\n")
                prevThread = slot.traceslot.slot_u.slot.threadid

            fo.write(systime + " " +
                # hex(slot.traceslot.slot_u.slot.threadid) + " " +isCurrent(idx, curidx))
                "%x" % c_uint(slot.traceslot.slot_u.slot.threadid).value + " " + self.isCurrent(idx, curidx))

            fidx = 0
            while (trcfmt[fidx].type != slot.traceslot.type and trcfmt[fidx].type):
                fidx += 1

            if trcfmt[fidx].fmt:
                i = 0
                parms = [0] * self.MAXTRCPARAMS  # simulate a tab whose length is MAXTRCPARAMS. That allows to access any element
                # with the index

                if c_uint(slot.traceslot.type).value & self.EXTSLOT:
                    nbargs = slot.traceslot.slot_u.firstSlot.id0
                    parms[i] = slot.traceslot.slot_u.firstSlot.id1
                    i += 1
                    if (slot.traceslot.slot_u.firstSlot.next >= self.NbSlots):
                        while (i < trcfmt[fidx].nbargs):
                            parms[i] = 0xbaadf00d
                            i += 1
                    else:
                        slot = self.trace_buffer[slot.traceslot.slot_u.firstSlot.next]
                        while (i < self.MAXTRCPARAMS and i < trcfmt[fidx].nbargs):

                            if c_uint(slot.traceslot.type).value != self.EXTSLOT:
                                parms[i] = 0xbaadf00d
                                i = i + 1

                            else:
                                parms[i] = slot.traceslot.slot_u.extSlot.extSlot0
                                i += 1
                                parms[i] = slot.traceslot.slot_u.extSlot.extSlot1
                                i += 1
                                parms[i] = slot.traceslot.slot_u.extSlot.extSlot2
                                i += 1
                                parms[i] = slot.traceslot.slot_u.extSlot.extSlot3
                                i += 1

                                if i < (nbargs - 1):
                                    if slot.traceslot.slot_u.extSlot.argnext.next >= self.NbSlots:
                                        while i < trcfmt[fidx].nbargs:
                                            parms[i] = 0xbaddf00d
                                            i += 1
                                        break
                                    else:
                                        slot = self.trace_buffer[slot.traceslot.slot_u.extSlot.argnext.next]
                                else:
                                    parms[i] = slot.traceslot.slot_u.extSlot.argnext.id2
                                    i += 1
                else:
                    if (i < trcfmt[fidx].nbargs):
                        parms[i] = slot.traceslot.slot_u.slot.id0
                        i += 1
                    if (i < trcfmt[fidx].nbargs):
                        parms[i] = slot.traceslot.slot_u.slot.id1
                        i += 1
                    if (i < trcfmt[fidx].nbargs):
                        parms[i] = slot.traceslot.slot_u.slot.id2
                        i += 1
                    while (i < self.MAXTRCPARAMS and i < trcfmt[fidx].nbargs):
                        parms[i] = 0xbaadf00d
                        i += 1
                NFPRINTF(trcfmt[fidx], parms, fo)

            else:
                fo.write("event {!r} id0= {!r} id1= {!r} id2= {!r}".format(hex(slot.traceslot.type), slot.traceslot.slot_u.
                                                                           slot.id0, slot.traceslot.slot_u.slot.id1,
                                                                           slot.traceslot.slot_u.slot.id2))
                if c_uint(slot.traceslot.type).value & self.EXTSLOT:
                    nbargs = slot.traceslot.slot_u.firstSlot.id0
                    arg = nbargs
                    while (arg > 0):

                        if c_uint(slot.traceslot.type).value != self.EXTSLOT:
                            fo.write("                arg[%02d]: ... OVERWRITTEN ...\n" % (nbargs - arg))
                            break
                        fo.write("                arg[%02d]: %08x %08x %08x %08x\n" % (nbargs - arg,
                                                                                       slot.traceslot.slot_u.extSlot.extSlot[
                                                                                           0],
                                                                                       slot.traceslot.slot_u.extSlot.extSlot[
                                                                                           1],
                                                                                       slot.traceslot.slot_u.extSlot.extSlot[
                                                                                           2],
                                                                                       slot.traceslot.slot_u.extSlot.extSlot[
                                                                                           3]))
                        arg -= 4
                        if (arg == 1):
                            fo.write("                arg[%02d]: %08x\n" % (
                            nbargs - arg, slot.traceslot.slot_u.extSlot.argnext.id2))
                            arg -= 1
                        else:
                            if (arg <= 0):
                                break
                            slot = self.trace_buffer[slot.traceslot.slot_u.extSlot.argnext.next]


class StopTraceExtraction(Exception):
    """Raised when the safetrcdump must be stopped """
    pass

def main(fileIn, os_server, determine_jet_lag_bool, jet_lag, fileOut):
    dumper = TraceDumper(os_server)

    if os.path.exists(fileOut):
        logger.warning(f"{fileOut} already exists")
        return

    fi = open(fileIn, "rb")
    fo = open(fileOut, "w")
    trcfmt = dumper.read_trace(fi)
    dumper.dumpTrace(trcfmt, fo, 0, determine_jet_lag_bool, jet_lag)
    fo.close()
    fi.close()

    try:
        # set date
        date_time = os.path.getmtime(fileIn)
        os.utime(fileOut, (date_time, date_time))
    except:
        pass
