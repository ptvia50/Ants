import sys,json; sys.path.insert(0,'/home/user/Ants/voix'); sys.path.insert(0,'/home/user/Ants/episodes/E01'); from voix import dire; from dialogues import DIALOGUES
J='/home/user/work/E01/voix/repliques.json'; info=json.load(open(J))
for r,(pl,pe,t,o) in zip(info,DIALOGUES):
    if r['texte']!=t: r['texte']=t; r['duree']=round(dire(pe,t,r['fichier'],reverb=o.get('reverb',False)),2); print(pl,r['duree'])
json.dump(info,open(J,'w'),ensure_ascii=False,indent=1)
