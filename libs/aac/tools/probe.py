
"""Finds the code tables of AAC by feeding made-up packets to a decoder (libfaad through its public interface) and
looking at the sound that comes out. No source code of the decoder is read."""
import ctypes, numpy as np, json, sys, re, html
L=ctypes.CDLL("libfaad.so.2")
class Conf(ctypes.Structure): _fields_=[("defObjectType",ctypes.c_ubyte),("defSampleRate",ctypes.c_ulong),("outputFormat",ctypes.c_ubyte),("downMatrix",ctypes.c_ubyte),("useOldADTSFormat",ctypes.c_ubyte),("dontUpSampleImplicitSBR",ctypes.c_ubyte)]
class Info(ctypes.Structure): _fields_=[("bytesconsumed",ctypes.c_ulong),("samples",ctypes.c_ulong),("channels",ctypes.c_ubyte),("error",ctypes.c_ubyte),("samplerate",ctypes.c_ulong),("rest",ctypes.c_ubyte*200)]
L.NeAACDecOpen.restype=ctypes.c_void_p
L.NeAACDecGetCurrentConfiguration.restype=ctypes.POINTER(Conf); L.NeAACDecGetCurrentConfiguration.argtypes=[ctypes.c_void_p]
L.NeAACDecSetConfiguration.argtypes=[ctypes.c_void_p,ctypes.POINTER(Conf)]
L.NeAACDecInit2.argtypes=[ctypes.c_void_p,ctypes.c_char_p,ctypes.c_ulong,ctypes.POINTER(ctypes.c_ulong),ctypes.POINTER(ctypes.c_ubyte)]
L.NeAACDecDecode.restype=ctypes.POINTER(ctypes.c_float); L.NeAACDecDecode.argtypes=[ctypes.c_void_p,ctypes.POINTER(Info),ctypes.c_char_p,ctypes.c_ulong]
class Dec:
    def __init__(s,sri=3,ch=1):
        s.h=L.NeAACDecOpen(); c=L.NeAACDecGetCurrentConfiguration(s.h); c.contents.outputFormat=4; c.contents.dontUpSampleImplicitSBR=1; c.contents.defObjectType=2
        L.NeAACDecSetConfiguration(s.h,c)
        v=(2<<11)|(sri<<7)|(ch<<3); a=bytes([v>>8,v&255]); r=ctypes.c_ulong(); n=ctypes.c_ubyte()
        assert L.NeAACDecInit2(s.h,a,2,ctypes.byref(r),ctypes.byref(n))==0
        s.i=Info()
    def __call__(s,b):
        b=b+b"\xff"*16
        p=L.NeAACDecDecode(s.h,ctypes.byref(s.i),b,len(b))
        if s.i.error or not s.i.samples: return None
        return np.ctypeslib.as_array(p,(s.i.samples,))[::s.i.channels].copy()
def pack(bits):
    bits+="1"*(-len(bits)%8); return int(bits,2).to_bytes(len(bits)//8,"big")
N=2048; n=np.arange(N); W=np.sin(np.pi/N*(n+.5))
C=np.cos(2*np.pi/N*np.outer(np.arange(1024)+.5,n+(N/2+1)/2)).astype(np.float64)
def mdct(x,K=1024): return 2*(C[:K]@(W*x))
def frame(cb,sf,first,bands=1,tail="1"*120):
    # id tag gain | reserved seq shape max_sfb pred | cb len | sf | pulse tns gain
    return pack("000"+"0000"+format(sf,"08b")+"0"+"00"+"0"+format(bands,"06b")+"0"+format(cb,"04b")+format(bands,"05b")+"0"*bands+"000"+first+tail)
SIL=pack("000"+"0000"+"01100100"+"0"+"00"+"0"+"000000"+"0"+"000"+"111")
