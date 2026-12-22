"""364. 공개 관광 179곳의 060 설명 벡터와 검색 방법 비교. 06/03 셀 6, 06/07 셀 2·3.
태그와 명시된 설명 단서만 판독한다. 체력·감정 회복·현장 혼잡에 정답을 붙이지 않는다.
"""
import sys, json, re, time, hashlib
from pathlib import Path
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from backend import _060_semantic_search as model

OUT=model.ROOT/'.verification/second-04'
TASKS=[
 ('고요','혼자 조용히 생각을 정리하고 싶은 여행|나만의 시간을 갖고 머릿속을 비울래|혼자 사색에 잠기고 싶어요'),
 ('교류','새로운 사람들과 어울리고 싶은 여행|모르는 이들과 친해질 기회가 있는 곳|사교적인 하루를 보내고 싶어'),
 ('휴식','아무것도 하지 않고 쉬고 싶은 여행|오늘은 느긋하게 쉬어 갈 곳이 필요해|바쁘게 움직이지 않고 휴식하고 싶어'),
 ('연인','연인과 기념일을 보내기 좋은 여행|우리 둘이 특별한 데이트를 하고 싶어|애인과 기억에 남을 하루를 보낼래'),
 ('부모','부모님과 무리하지 않고 다닐 수 있는 여행|걸음이 느린 어머니도 편한 곳으로|아빠와 쉬엄쉬엄 다닐래'),
 ('실내','비가 오는 날 실내에서 즐기는 여행|우산 없이 건물 안에서 놀고 싶어|폭우를 피할 수 있는 곳'),
 ('무료','비용 부담이 적은 여행|지갑이 얇아서 무료 입장이 좋아|돈 안 들이고 구경할래'),
 ('지침','감정적으로 지친 상태에서 즐기는 여행|마음에 여유가 필요한 날|기운이 떨어졌을 때 갈 만한 곳')]


def checks(k,p):
    source=p['description']or ''
    return {'고요':bool(re.search('조용|한적|사색',source)),
            '교류':'사교'in p['activities'],'휴식':'휴식'in p['activities'],
            '연인':bool(re.search('데이트|연인',source)),
            '실내':p.get('indoor') is True,'무료':p['cost_verified']and p.get('cost')=='무료'}.get(k)


def run(tag):
    assert tag.isalnum()
    base=model.ROOT/'data/processed/tourism'
    places=sum([json.loads((base/(n+'.json')).read_bytes())['places']for n in ('recommendations','bulk-recommendations')],[])
    assert len({p['id']for p in places})==len(places)
    out=OUT/tag;out.mkdir()
    docs=[model.document(p)for p in places]
    # 060 캐시를 읽기만 한다. 없는 벡터는 연구 결과 폴더의 행렬에만 둔다.
    start=time.perf_counter()
    paths=[model.CACHE_DIR/(hashlib.sha256(f'{model.REVISION}\n{model.DOC_VERSION}\n{doc}'.encode()).hexdigest()+'.npy')for doc in docs]
    def vector(path,doc):
        if path.is_file():
            z=np.load(path,allow_pickle=False).reshape(-1)
            if z.shape==(model.DIMENSION,) and np.isfinite(z).all():return z
        return model.encode([doc])[0]
    mat=np.stack([vector(p,s)for p,s in zip(paths,docs)])
    np.save(out/'doc.npy',mat)
    count=sum(p.is_file()for p in paths)
    info={'cached':count,'n':len(places),'sec':time.perf_counter()-start,'ids':[p['id'] for p in places],'revision':model.REVISION}
    tf=TfidfVectorizer(analyzer='char',ngram_range=(2,4))
    index=tf.fit_transform(docs)
    results=[]
    for k,sentences in TASKS:
        relevant=[checks(k,p)for p in places]
        for s in sentences.split('|'):
            lex=(index@tf.transform([s]).T).toarray()[:,0]
            sem=mat@model.encode([s])[0]
            def scale(z):return (z-z.min())/max(1e-8,np.ptp(z))
            for method,z in [('word',lex),('semantic',sem),('mixed',.4*scale(lex)+.6*scale(sem))]:
                idx=np.argsort(-z,kind='stable')[:5] if np.max(z)>0 else []
                shown=[dict(name=places[i]['name_ko'],id=places[i]['id'],score=float(z[i]),basis=relevant[i])for i in idx]
                results.append(dict(theme=k,query=s,method=method,available=relevant.count(True),
                     any5=any(t['basis']for t in shown)if True in relevant else None,
                     hit=bool(shown and shown[0]['basis'])if True in relevant else None,shown=shown))
    (out/'summary.json').write_text(json.dumps(dict(**info,results=results),ensure_ascii=False,indent=1),'utf8')
    print(info['n'],count)
    for method in ('word','semantic','mixed'):
        part=[z for z in results if z['method']==method and z['available']]
        print(method,len(part),sum(z['hit']for z in part),sum(z['any5']for z in part))


if __name__=='__main__':run(sys.argv[1])
