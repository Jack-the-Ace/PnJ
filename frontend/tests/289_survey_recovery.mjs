// [수업 기반] 01_Python/01_basic.py 56~83행의 목록·사전, 08/02 94~116행의 조건별 분기.
// [PnJ 적용] 014의 격리된 재검사에서 28번 저장 전 단절과 저장 뒤 응답 유실을 구분하고 재개 위치를 돌려준다.
import assert from 'node:assert/strict'
import { writeFile } from 'node:fs/promises'
import path from 'node:path'

export async function surveyRecovery({page, run, action, me, question, radio, checked, capture, survey, neutral}) {
  const index=27
  const item=i=>question(page,survey.questions[i].id)
  const choose=i=>radio(page,neutral(i)).click()
  const next=()=>action(page,'다음').click()
  const alert=page.getByRole('alert')
  const evidence=[]
  const faults=[]
  for(let i=0;i<index;i++){
    await item(i).waitFor()
    await choose(i)
    await next()
  }
  await item(index).waitFor()
  const {draft:before,latest}=await me(page)
  assert.equal(before.position,index)
  assert.equal(before.answers.length,index)
  const target='**/api/assessments/'+before.id+'/draft'
  // 연결만 끊는다. 저장 후 응답 유실은 실제 서버에 PUT을 한 번 전달한 다음 브라우저 응답만 차단한다.
  async function interrupt(phase,forward=false){
    await page.route(target,async route=>{
      const request=route.request()
      assert.equal(request.method(),'PUT')
      const {position,revision}=request.postDataJSON()
      const status=forward?(await route.fetch({maxRetries:0})).status():null
      faults.push({phase,position,revision,status})
      await route.abort('connectionfailed')
    },{times:1})
  }
  async function log(name,expected,message){
    if(message) await alert.filter({hasText:message}).waitFor()
    const {draft}=await me(page)
    assert.deepEqual(draft,expected)
    await capture(page,name)
    evidence.push({name,revision:draft.revision,position:draft.position,answers:draft.answers.length,
      feedback:message?await alert.textContent():''})
  }
  await interrupt('응답 저장 전')
  await choose(index)
  await log('28-answer-failed',before,'원하는 답을 다시 선택')
  await choose(index)
  await checked(page,neutral(index))
  const {draft:answered}=await me(page)
  assert.equal(answered.revision,before.revision+1)
  assert.equal(answered.answers.length,index+1)
  await interrupt('위치 저장 전')
  await next()
  await log('28-next-failed',answered,'‘다음’을 다시 눌러')
  await page.reload()
  await item(index).waitFor()
  await checked(page,neutral(index))
  await log('28-restored',answered)
  await interrupt('위치 저장 성공 뒤',true)
  await next()
  const moved={...answered,position:index+1,revision:answered.revision+1}
  await log('28-lost-reply',moved,'‘다음’을 다시 눌러')
  assert.deepEqual(faults.map(f=>f.status),[null,null,200])
  const conflict=page.waitForResponse(r=>r.request().method()==='PUT' && r.url().endsWith('/draft'))
  await next()
  assert.equal((await conflict).status(),409)
  await item(index+1).waitFor()
  await log('29-resumed',moved,'최신 응답을 불러왔어요')
  assert.deepEqual((await me(page)).latest,latest)
  await writeFile(path.join(run,'survey-recovery.json'),JSON.stringify({faults,evidence,
    conflict:409,originalPreserved:true,question:survey.questions[index].id},null,2),{flag:'wx'})
  // 이어지는 014가 나머지 문항, 새 결과 12축과 첫 검사 기록도 다시 확인한다.
  return index+1
}
