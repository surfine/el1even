"""place.py: the library of instruments, the timetable and the folder for the sound files.
MGAUDIO: the lib/audio folder of https://github.com/vincentwei1021/mg-styles-15 (MIT; its samples are CC0)"""
import os,sys,json
HERE=os.path.dirname(os.path.abspath(__file__)); lib=os.environ.get('MGAUDIO')
if not lib or not os.path.isdir(os.path.join(lib,'mgaudio')): sys.exit('Set MGAUDIO to the lib/audio folder of mg-styles-15.')
sys.path.insert(0,lib); OUT=os.path.join(os.environ.get('EL1EVEN_FILM_WORK') or os.path.join(os.path.dirname(HERE),'work'),'music',''); os.makedirs(OUT,exist_ok=True)
_c=json.load(open(os.path.join(HERE,'cues.json'))); LEN,CUES,COUNTER=_c['length'],_c['cues'],_c['counter']
