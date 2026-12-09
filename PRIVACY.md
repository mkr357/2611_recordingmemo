# 개인정보처리방침 (drive2notion)

시행일: 2026년 12월 9일

drive2notion은 사용자가 **자기 PC에 직접 설치해 혼자 쓰는 프로그램**입니다. 개발자가 운영하는 서버는 없으며, 개발자는 사용자의 녹음·글·계정 정보를 받거나 보관하지 않습니다. 아래에 적힌 곳 말고는 어디로도 정보를 보내지 않습니다.

## 한눈에 보기

| 무엇을 | 어디서 처리되나 | 어디에 남나 |
|---|---|---|
| Drive 녹음 파일(M4A·MP3) | 사용자 PC에서 받아쓰기 | 받아쓰기가 끝나면 PC에서 바로 지움 |
| 받아쓴 글(전사문) | Anthropic(Claude)에서 정리 | PC에 30일, Notion 페이지에 계속 |
| 정리 결과(제목·요약·할 일) | 사용자의 Notion | Notion 페이지, PC에 30일 |
| Google 로그인 토큰 | 사용자 PC | PC (권한을 취소하거나 지울 때까지) |

## 1. 접근하는 정보

### Google Drive

- **요청하는 권한:** Google Drive 전체 권한(`https://www.googleapis.com/auth/drive`).
- **이 권한이 필요한 이유:** 처리가 끝난 녹음을 같은 폴더 안의 `처리완료` 폴더로 옮기고, 그 폴더가 없으면 새로 만들기 때문입니다. 읽기 전용 권한으로는 파일을 옮길 수 없습니다.
- **실제로 하는 일:** 사용자가 설정한 폴더 **하나**에서만 아래 일을 합니다. 그 폴더 밖의 파일은 찾거나, 읽거나, 바꾸지 않습니다.
  - 파일 목록 보기: 파일 이름, 종류, 크기, MD5 값, 만든 시각, Drive 링크
  - M4A·MP3 파일 내려받기
  - `처리완료` 폴더 만들기, 처리한 파일을 그 폴더로 옮기기
- **파일을 지우지 않습니다.** Drive의 파일 내용을 고치지도 않습니다.

### Google 계정 이메일 주소

로그인할 때(`drive2notion auth`) 어느 계정으로 로그인했는지 화면에 한 번 보여 주는 데만 씁니다. 저장하지 않습니다.

## 2. 정보가 처리되는 곳

1. **받아쓰기(음성 인식): 사용자의 PC**
   녹음은 사용자 PC 안에서 Whisper로 받아 적습니다. Mac은 mlx-whisper, Windows는 faster-whisper를 씁니다. 녹음 파일은 다른 음성 인식 서비스로 보내지 않습니다. 처음 실행할 때 Whisper 모델 파일을 Hugging Face에서 내려받지만, 이때 사용자 정보는 보내지 않습니다.

2. **정리: Anthropic (Claude)**
   사용자가 자기 PC에서 로그인한 Claude Code 계정을 통해 아래 내용만 Anthropic에 보냅니다.
   - 받아 적은 글(전사문)
   - 녹음 파일 이름, 녹음 시각, 녹음 길이
   - 사용자가 설정 파일에 적은 용어 목록(있을 때만)

   **녹음 파일 자체는 보내지 않습니다.** 정리하는 동안 Claude가 PC에서 명령을 실행하거나 파일을 읽지 못하도록 모든 도구를 꺼 둡니다. Anthropic이 이 내용을 어떻게 다루는지는 사용자의 Anthropic 계정 설정과 [Anthropic 개인정보처리방침](https://www.anthropic.com/legal/privacy)을 따릅니다.

3. **저장: 사용자의 Notion**
   사용자가 지정한 Notion 부모 페이지 아래에 녹음 하나당 페이지를 하나 만듭니다. 페이지에는 아래 내용이 들어갑니다.
   - 제목, 요약, 주요 내용, 결정 사항, 할 일
   - 원본 파일 이름, 녹음 시각과 길이, Drive 파일 링크
   - 받아 적은 글 전체

## 3. PC에 남는 것

모두 사용자 PC에만 저장되고, 개발자에게 전송되지 않습니다.

| 파일 | 위치 | 내용 | 보관 기간 |
|---|---|---|---|
| Google 로그인 토큰 | `~/.config/drive2notion/google-token.json` (Windows: `C:\Users\<사용자>\.config\drive2notion\`) | Drive 접근용 토큰 | 사용자가 지울 때까지 |
| 연결 설정 | 프로그램 폴더의 `.env` | Google 클라이언트 ID·비밀번호, Notion 토큰, 폴더·페이지 ID | 사용자가 지울 때까지 |
| 내려받은 녹음 | `data/tmp/` | 받아쓰기용 임시 파일 | 받아쓰기가 끝나면 바로 삭제 (남은 임시 파일은 하루 뒤 삭제) |
| 전사문·정리 결과·Notion 미리보기 | `data/transcripts/`, `data/summaries/`, `data/notion_preview/` | 받아 적은 글, 정리 결과 | 처리가 끝난 뒤 30일 |
| 처리 기록 | `data/state.db` | 파일 이름, Drive 파일 ID·링크, MD5, 처리 단계, 오류 메시지, Notion 페이지 주소 | 사용자가 지울 때까지 (같은 파일을 두 번 처리하지 않으려고 남김) |
| 실행 로그 | `data/logs/` | 처리한 파일 이름, 정리 제목, 진행 상황과 오류 | 파일 하나가 5MB를 넘으면 새 파일로 바뀌고, 최대 6개까지 보관 |

Claude Code는 자체 대화 기록을 사용자 PC에 남길 수 있습니다(보통 `~/.claude/` 아래). 이 기록은 Claude Code 설정을 따릅니다.

## 4. Google 사용자 데이터 사용 원칙

이 프로그램이 Google API로 받은 정보는 **녹음을 받아 적고, 정리하고, 사용자의 Notion에 저장하는 일**에만 씁니다. 광고에 쓰거나, 팔거나, 위에 적은 곳 말고 다른 곳에 넘기지 않습니다. 이 프로그램은 [Google API 서비스 사용자 데이터 정책](https://developers.google.com/terms/api-services-user-data-policy)과 그 정책의 제한적 사용(Limited Use) 요구 사항을 따릅니다.

## 5. 권한 취소와 데이터 삭제

언제든 아래 방법으로 연결을 끊고 데이터를 지울 수 있습니다.

1. **Google Drive 접근 취소:** Google 계정의 [타사 앱 및 서비스](https://myaccount.google.com/connections) 화면에서 이 앱을 고른 뒤 **액세스 권한 삭제**를 누릅니다. 바로 Drive에 접근할 수 없게 됩니다.
2. **Notion 연결 해제:** Notion 부모 페이지의 **⋯ → 연결**에서 이 통합을 빼거나, [Notion 통합 관리](https://www.notion.so/profile/integrations)에서 통합을 삭제합니다. 이미 만들어진 Notion 페이지는 Notion에서 직접 지울 수 있습니다.
3. **PC에 남은 정보 삭제:** 아래 파일과 폴더를 지웁니다.
   - `~/.config/drive2notion/` 폴더 (로그인 토큰)
   - 프로그램 폴더의 `.env` 파일과 `data/` 폴더
4. **Anthropic에 보낸 내용:** 사용자의 Claude 계정 설정에서 대화 기록을 관리하거나 삭제를 요청할 수 있습니다.

## 6. 문의

궁금한 점은 이 저장소의 [GitHub Issues](https://github.com/mkr357/2611_recordingmemo/issues)에 남겨 주세요.

## 7. 변경

이 방침이 바뀌면 이 파일을 고치고, 위의 시행일을 새 날짜로 바꿉니다. 바뀐 내역은 저장소의 커밋 기록에서 볼 수 있습니다.
