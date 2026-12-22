"""319. PnJ 일상대화 전용 문항. 01_basic.py의 목록과 사전으로 선택지와 직접 쓴 뜻·예시를 관리한다.
영어판은 같은 농담의 직역 대신 영어에서 실제로 성립하는 문답을 사용한다.
"""

BALANCE = """비 오는 창가에서 독서|햇볕 드는 마당에서 낮잠
바닷가 첫차|산 정상의 일몰
매일 다른 빵집|단골 밥집의 지정석
한 달간 사진 없이 여행|한 장의 사진만 무한 인화
모든 동물의 말 이해하기|세상 모든 악기 연주하기
평생 김치찌개|평생 된장찌개
비밀 정원 갖기|작은 영화관 갖기
계획 없이 기차 타기|지도에 핀부터 꽂기
따뜻한 붕어빵 꼬리|갓 구운 호떡 한입
과거의 나와 산책|미래의 나와 점심
하루 동안 작아지기|하루 동안 투명해지기
산골 별장 한 주|도심 호텔 이틀
친구가 고른 책|표지만 보고 산 책
바삭한 감자튀김|포근한 감자수프
창가 자리 긴 비행|통로 자리 짧은 비행
시간을 멈추는 시계|어디든 갈 수 있는 문
바람 부는 날 자전거|눈 오는 날 기차
나만의 향수 만들기|내 이름을 딴 디저트 만들기
고양이 카페 운영|강아지 운동장 운영
낯선 사람들과 합창|혼자 무대에서 춤
매주 새로운 취미|한 가지 취미의 달인
딱 하루 휴대폰 없이|일주일 배달 없이
순간이동 가능한 가방|물건을 찾아주는 지갑
박물관 야간 개장|새벽 꽃시장
아침형 인간 되기|밤에 집중력 두 배
오늘 저녁을 요리하기|다음 날 도시락 싸기
깊은 바다 탐험|달 위에 발자국 남기기
공연 맨 앞 가장자리|공연 맨 뒤 정중앙
에어컨 없는 여름 캠핑|난방 없는 겨울 차박
내 얘기를 소재로 한 소설|내 취향으로 만든 노래""".splitlines()

# 표제 | 답과 허용 표현 | 힌트 | 실제 쓰임
SLANG = """오운완|오늘 운동 완료/오늘 운동 끝|운동한 뒤 남겨요|산책까지 마쳤다, 오운완!
꾸안꾸|꾸민 듯 안 꾸민 듯/꾸민듯 안꾸민|자연스러운 옷차림이에요|흰 셔츠에 청바지로 꾸안꾸 완성.
점메추|점심 메뉴 추천/점심메뉴 추천해줘|정오쯤 고민해요|오늘도 고민이네. 점메추 부탁해!
저메추|저녁 메뉴 추천|퇴근길에 자주 해요|배고프다. 저메추 좀!
내돈내산|내 돈 주고 내가 산/내 돈으로 내가 산/내돈주고내가샀다|협찬 없이 샀어요|이번 후기는 내돈내산이에요.
소확행|소소하지만 확실한 행복/작지만 확실한 행복|일상의 작은 기쁨이에요|퇴근길 빵 한 봉지가 내 소확행이야.
갑분싸|갑자기 분위기가 싸해짐/갑자기 분위기 싸해짐|대화가 뚝 끊겨요|농담 한마디에 갑분싸가 됐어.
알잘딱깔센|알아서 잘 딱 깔끔하고 센스 있게/알아서 잘 딱 깔끔하게 센스있게|일 처리에 대한 기대예요|사진 정리를 알잘딱깔센으로 해줬어.
갓생|부지런하고 계획적인 삶/부지런한 삶/성실한 삶|하루를 알차게 보내요|아침 운동에 독서까지, 오늘 갓생 살았다.
가심비|가격 대비 심리적 만족/가격 대비 마음의 만족|값과 마음을 비교해요|기분까지 좋아지는 가심비 좋은 선물이야.
킹받네|정말 열받네/엄청 짜증나/열받네/열받는다|화를 강조해요. 장난스러운 맥락도 있어요|한 점 차이로 지다니 킹받네.
원영적 사고|아쉬운 상황에서도 좋은 면을 찾는 긍정적 사고/긍정적인 사고/긍정적으로 생각하기/긍정적 사고|같은 상황을 좋게 다시 보는 태도예요|버스를 놓쳐서 꽃을 더 봤네. 원영적 사고야.
스불재|스스로 불러온 재앙/스스로 불러들인 재앙|원인은 본인에게 있어요|알람을 끄고 다시 잤으니 스불재지.
만반잘부|만나서 반가워 잘 부탁해/만나서 반갑고 잘 부탁해|첫인사예요|새 모임 친구들, 만반잘부!
자만추|자연스러운 만남 추구/자연스러운 만남을 추구|어떻게 만나고 싶은지 말해요|소개팅보다는 자만추가 좋아.
복세편살|복잡한 세상 편하게 살자|애쓰는 사람에게 해요|오늘은 좀 쉬자. 복세편살!
별다줄|별걸 다 줄인다/별걸 다 줄이네|줄임말 자체에 대한 말이에요|이것도 줄여? 정말 별다줄이다.
얼죽아|얼어 죽어도 아이스 아메리카노/얼어죽어도 아이스아메리카노|추운 날에도 찬 커피예요|한겨울에도 나는 얼죽아야.
혼밥|혼자 밥 먹기/혼자 먹는 밥/혼자 식사|한 사람의 식탁이에요|오늘 점심은 혼밥이야.
혼영|혼자 영화 보기/혼자 보는 영화|극장에 한 명만 가요|주말엔 혼영하러 가야지.
호캉스|호텔에서 보내는 휴가/호텔 바캉스/호텔에서 휴가|숙소가 곧 목적지예요|이번 휴가는 수영장 있는 곳에서 호캉스!
먹방|먹는 방송/음식 먹는 방송|음식과 영상이에요|야식 먹방 보다가 배고파졌어.
문찐|문화 찐따/유행에 어두운 사람|유행을 잘 모른다는 자조로도 써요|그 밈을 나만 몰랐네. 나 문찐인가 봐.
덕질|좋아하는 분야에 깊이 빠져 즐기는 활동/팬 활동|작품이나 가수를 좋아하며 해요|사진을 모으면서 덕질을 시작했어.
손민수|남의 스타일을 따라 하는 것/따라하기/따라 사기|옷이나 물건을 보고 똑같이 사요|그 모자가 예뻐서 나도 손민수했어.
취저|취향 저격/내 취향에 딱 맞음|마음에 쏙 들어요|이 노래 완전 취저야.
칼퇴|정시에 퇴근/정시 퇴근|일이 끝나는 시각이에요|오늘은 칼퇴하고 산책할래.
불금|불타는 금요일|주말 바로 전날이에요|오늘은 불금이니 영화 볼까?
갠톡|개인 톡/개인 메시지/개인 카톡|단체방 밖에서 해요|시간은 갠톡으로 정하자.
안물안궁|안 물어봤고 안 궁금하다/안 물어봤고 안 궁금해|상대가 무안할 수 있는 표현이에요|친구끼리도 안물안궁은 조심해서 써요.
당모치|당연히 모든 치킨은 옳다|닭 요리를 좋아하는 말이에요|양념이냐 간장이냐고? 당모치지!""".splitlines()

# 질문 | 답 | 해설
JOKES = """왕이 넘어지면?|킹콩|왕은 킹, 넘어지며 콩!
사과가 웃으면?|풋사과|풋 하고 웃는 사과예요.
세상에서 가장 뜨거운 과일은?|천도복숭아|온도가 천 도인 복숭아래요.
소가 웃으면?|우하하|소 우(牛)에 하하를 붙였어요.
오리가 얼면?|언덕|‘언’ 오리, 영어로 덕이에요.
신하가 왕에게 공을 던지며 하는 말은?|송구하옵니다|공을 던지는 송구와 미안하다는 송구가 겹쳐요.
자동차를 톡 하고 치면?|카톡|자동차 카에 톡!
가장 억울한 도형은?|원통|너무 억울해서 원통하대요.
세상에서 가장 지루한 중학교는?|로딩 중|계속 기다리기만 하는 중이에요.
아몬드가 세상을 떠나면?|다이아몬드|영어로 죽다는 다이, 뒤에 아몬드를 붙여요.
신발이 화를 내면?|신발끈|신이 발끈한 거예요.
도둑이 가장 싫어하는 아이스크림은?|누가바|‘누가 봐!’로 들리니까요.
세상에서 가장 급한 떡은?|헐레벌떡|숨 가쁘게 뛰어온 떡이에요.
곰을 뒤집어 놓으면?|문|한글 ‘곰’을 반 바퀴 돌려 보세요.
소가 계단을 올라가면?|소오름|소가 오르는 거라 소 오름이에요.
딸기가 직장을 잃으면?|딸기시럽|딸기의 실업을 소리 내면 시럽이 돼요.
항상 미안해하는 동물은?|오소리|영어로 ‘오, 쏘리!’ 하고 사과해요.
배가 노래하면?|뱃노래|배에서 부르는 노래를 배가 직접 불러요.
물고기가 싫어하는 물은?|그물|물인 줄 알고 들어가면 잡혀요.
새우가 주인공인 드라마는?|대하드라마|큰 새우도 대하라고 해요.
가장 쉬운 숫자는?|십구만|‘쉽구만!’과 비슷하게 들려요.
한글 자음 중 가장 싱거운 것은?|ㅁ|미음은 간을 약하게 하는 음식이기도 해요.
세상에서 가장 긴 음식은?|참기름|참 길다는 말을 ‘참 기름’처럼 읽었어요.
소가 노래를 부르면?|소송|소가 부르는 송, 영어로 노래예요.
빵이 목장에 간 이유는?|소보로|‘소 보러’ 갔대요.
세상에서 가장 차가운 바다는?|썰렁해|썰렁하다는 말 끝을 바다 해로 읽었어요.
고등어가 학교에 가면 어느 학교일까요?|고등학교|고등어 앞의 ‘고등’과 같은 이름이에요.
반성문을 영어로 하면?|글로벌|글을 써서 받는 벌이라 ‘글로 벌’이에요.
만두가 다투다가 화해하며 하는 말은?|그만두자|싸움을 그만하자는 말 안에 만두가 숨어 있어요.
세상에서 가장 뜨거운 전화는?|화상전화|영상 통화의 화상과 뜨거워서 입는 화상이 같아요.
세상에서 가장 착한 사자는?|자원봉사자|자원봉사를 하는 사람의 끝 두 글자가 사자예요.""".splitlines()
# 영어 화면에서도 처음부터 끝까지 현지 문답으로 진행한다.
EN_BALANCE="""Rainy reading|Sunny nap
Dawn beach|Mountain sunset
New bakeries|A regular diner
No photos for a month|Unlimited prints of one photo
Talk to animals|Play every instrument
Noodle soup|Tomato stew
Secret garden|Private cinema
Mystery train|Mapped trail
Hot waffles|Fresh doughnuts
Walk with past you|Lunch with future you
Shrink for a day|Turn invisible
A week in a cabin|Two hotel nights
A friend's book pick|Pick by its cover
Crispy fries|Creamy soup
Long window flight|Short aisle flight
Pause time|A magic door
Windy bike ride|Snowy train ride
Design a scent|Invent a dessert
Run a cat cafe|Run a dog park
Sing in a choir|Dance solo
New weekly hobbies|Master one craft
No phone for a day|No deliveries for a week
Teleporting backpack|Self-finding wallet
Museum at night|Flower market at dawn
Early bird|Night owl
Cook dinner|Pack lunch
Visit the deep sea|Walk on the moon
Front row corner|Back row center
Summer camping|Winter van trip
A novel about you|Your own song""".splitlines()
EN_SLANG=[f"{k}|{a}|{a.split()[0]}…|{e}"for k,a,e in (s.split(':') for s in """BRB:be right back:BRB, my tea is ready.
IMO:in my opinion:That was the best track, IMO.
ICYMI:in case you missed it:ICYMI, we won!
BTW:by the way:BTW, the train is here.
TBH:to be honest:TBH, I like both.
IDK:I don't know:IDK where to start.
FOMO:fear of missing out:My FOMO made me join.
JOMO:joy of missing out:Home alone and loving the JOMO.
TLDR:too long didn't read:TLDR, bring boots.
IRL:in real life:We finally met IRL.
FYI:for your information:FYI, it opens late.
BFF:best friends forever:Meet my BFF.
DM:direct message:Send me a DM.
LOL:laughing out loud:That pun, LOL!
GOAT:greatest of all time:She's the GOAT.
TIL:today I learned:TIL how to knit.
IYKYK:if you know you know:That last scene, IYKYK.
AFK:away from keyboard:Going AFK for lunch.
NGL:not gonna lie:NGL, that was fun.
OOTD:outfit of the day:Here's my OOTD.
TMI:too much information:Oops, TMI.
OMW:on my way:I'm OMW!
IMHO:in my humble opinion:IMHO, tea wins.
BTS:behind the scenes:Enjoy the BTS clips.
AMA:ask me anything:Chef here, AMA.
FTW:for the win:Rain boots FTW.
NVM:never mind:NVM, found it.
LMK:let me know:LMK if you're free.
WIP:work in progress:This sketch is a WIP.
POV:point of view:Try a different POV.""".splitlines())]
EN_JOKES="""How do trees get online?|They log in.|A log comes from a tree.
What do clouds wear?|Thunderwear.|Thunder meets underwear.
What instrument does a fish play?|Bass.|A bass is a fish and an instrument.
Why are stairs suspicious?|They're up to something.|They literally lead up.
What does a lemon say at the door?|Let me in!|It sounds like lemon.
How does a moon get a haircut?|Eclipse it.|It clips it!
Why did the bike fall over?|It was two-tired.|Two tires sound like too tired.
How do you organize a space party?|Planet.|Plan it!
Why was the math book sad?|Too many problems.|Math exercises are problems.
Where does a cow go on holiday?|The moo-seum.|A museum with a moo.
What does a nosey pepper do?|Gets jalapeño business.|It sounds like all up in your business.
Why was the belt arrested?|Holding up trousers.|A hold-up is a robbery too.
What do you call a sleeping bull?|Bulldozer.|A bull who dozes.
How do you catch a squirrel?|Act nuts.|Squirrels like nuts.
What's a pirate's favorite letter after R?|The C.|The sea!
What do you call fake noodles?|Impasta.|An impostor made of pasta.
What did one wall tell the other?|Meet you at the corner.|Two walls meet there.
Why did the golfer pack two shirts?|In case of a hole in one.|A shirt can have a hole too.
Why can you never trust atoms?|They make up everything.|Make up also means invent.
What do you call a bear with no teeth?|A gummy bear.|Just gums left.
What is brown and sticky?|A stick.|Stick-y!
Why did the cookie see a doctor?|It felt crummy.|Cookies make crumbs.
What place has the most stories?|A library.|Stories are tales or floors.
Why are frogs so happy?|They eat what bugs them.|Bugs are insects or annoyances.
Where do pencils go on vacation?|Pennsylvania.|It starts with pen.
Why don't eggs tell jokes?|They'd crack up.|Laughing hard is cracking up.
Why did the picture go to jail?|It was framed.|Framed also means falsely accused.
What's a dentist's favorite time?|Tooth hurty.|It sounds like two thirty.
Why did the boat join the crowd?|Pier pressure.|Pier sounds like peer.
What kind of shoes do spies wear?|Sneakers.|They sneak around.""".splitlines()

