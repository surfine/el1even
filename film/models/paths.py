"""paths.py: where the models put what they make.  Set EL1EVEN_FILM_WORK to use another folder"""
import os,sys
WORK=os.environ.get('EL1EVEN_FILM_WORK') or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),'work'); WORK=os.path.join(WORK,'')
for d in('penguin','display','robot'): os.makedirs(WORK+d,exist_ok=True)
def args():
    """what stands after -- in Blender, or after the script in Python"""
    a=sys.argv; return a[a.index('--')+1:] if '--' in a else [] if '-P' in a else a[1:]
