# blog-auto-agent — 블로그 자동화 에이전트

블로그 글을 **쓰고 · 그림을 만들고 · 네이버 블로그에 임시저장까지** 해 두는 Claude 플러그인입니다. 마지막 **발행 단추는 언제나 사람이** 누릅니다.

> 🎬 영상: https://youtu.be/YfCio8nfp1k

AnotherSelf 유튜브 12회에서 만든 에이전트입니다. 완성품이 아니라 **프로토타입**이에요. 처음 글이 마음에 안 들어도, 고친 말이 기록에 쌓여 다음 글에 쓰입니다.

## 길은 두 가지

| 길 | 이렇게 말하면 | 하는 일 |
|---|---|---|
| **같이 쓰기** | `블로그 글 쓰자` | 할 말 정하기 → 뼈대 → 초안 → 편집자 → 언어로 놀기. 고르는 일은 내가 합니다 |
| **맡기기** | `알아서 써 줘` | 요즘 글 · 기사를 조사해 글감을 고르고, 쓰고, 그리고, 임시저장까지 합니다 |

다섯 단계는 Felix Rieseberg의 글 [The slop machine is a great editor](https://felixrieseberg.com/the-slop-machine-is-a-great-editor/)를 바탕으로 제가 에이전트로 옮긴 것입니다. 원저자나 Anthropic이 만들거나 보증한 도구가 아닙니다.

## 1. 준비물

- **Claude 데스크톱 앱(코드 탭)** 또는 Claude Code
- **Python 3** — 따로 더 깔 것은 없습니다
- **Aside 브라우저** — 네이버 · Gemini · ChatGPT에 로그인해 둡니다(그림은 Gemini로 먼저, 막히면 ChatGPT로 만듭니다)
- **Aside 연결** — 코드 탭에 아래 글을 붙여 넣습니다

```
이 명령을 실행해 줘: claude mcp add --scope user aside -- aside mcp
```

윈도우에서 만들고 써 봤습니다. 맥에서는 확인하지 못했습니다.

## 2. 설치

코드 탭에 그대로 붙여 넣고, 끝나면 앱을 껐다 켭니다.

```
이 두 명령을 차례로 실행해 줘:
claude plugin marketplace add themaker-pcw/blog-auto-agent
claude plugin install blog-auto-agent@blog-auto-agent
```

## 3. 쓰기

```
/blog-auto-agent:run 블로그 글 쓰자
```

```
/blog-auto-agent:run 알아서 써 줘
```

처음 한 번은 블로그 주소와 하는 일을 묻습니다. 블로그가 없으면 없다고 답하면 됩니다. 평소 기록과 섞지 않고 시험해 보려면 말 끝에 `시험 모드`를 붙이세요.

## 알아 둘 것

- **올리기 전에 꼭 한 번 읽어 보세요.** AI가 한 번 더 점검해도 틀린 말이 남을 수 있습니다.
- 맡기기는 영상에서 한 편에 40분쯤 걸렸습니다. 글 길이와 그림 수에 따라 달라집니다.
- 내 답 · 말투 · 쓴 글은 내 컴퓨터의 `blog-auto-agent` 폴더(사용자 폴더 아래)에 저장됩니다. 글을 쓰는 동안 그 내용은 Claude에, 그림 설명은 Gemini · ChatGPT에 전달됩니다.
- 글 재료를 찾으려고 내 컴퓨터의 Claude 작업 기록을 볼 수 있습니다. 볼지 말지와 볼 폴더를 먼저 묻습니다. 원하지 않으면 `아니오`를 고르세요.
- 남의 블로그는 읽기만 합니다. 네이버 화면이 바뀌면 임시저장이 안 될 수 있고, 그때는 글과 그림이 파일로 남습니다.

## 잘 안 될 때

| 이럴 때 | 이렇게 |
|---|---|
| Aside가 없다고 멈춤 | Aside를 켜고 위의 연결 명령을 실행한 뒤 앱을 다시 켭니다 |
| 로그인하라고 나옴 | Aside에서 네이버 · Gemini · ChatGPT에 로그인합니다 |
| 파이썬이 없다고 나옴 | python.org에서 Python 3을 설치합니다 |
| 폴더에 써도 되는지 물음 | 기록 폴더를 처음 만드는 것이니 허락하면 됩니다 |

만든 사람: AnotherSelf (유튜브 @anotherself-kong)
