<div align="center">

<img src="../../.github/assets/logo.png" width="96" height="96" alt="Ren'Py 게임 번역 도구 로고">

# Ren'Py 게임 번역 도구

**비주얼 노벨의 중국어 현지화를 위한 올인원 AI 번역 작업 환경**
<br>
<sub>게임을 가져와 자동으로 압축을 풀고, 캐릭터 프로필을 참고해 정교하게 번역하고, 새 버전으로 번역을 손쉽게 이전하고, 컴파일 오류를 자동으로 수정해 클릭 한 번으로 패키지를 만듭니다</sub>

<br>

[![최신 버전](https://img.shields.io/github/v/release/yschdxm/renpy-translator?style=flat-square&color=2563eb&label=%EC%B5%9C%EC%8B%A0%20%EB%B2%84%EC%A0%84)](https://github.com/yschdxm/renpy-translator/releases)
[![총 다운로드 수](https://img.shields.io/github/downloads/yschdxm/renpy-translator/total?style=flat-square&color=334155&label=%EC%B4%9D%20%EB%8B%A4%EC%9A%B4%EB%A1%9C%EB%93%9C%20%EC%88%98)](https://github.com/yschdxm/renpy-translator/releases)
[![지원 플랫폼](https://img.shields.io/badge/%EC%A7%80%EC%9B%90%20%ED%94%8C%EB%9E%AB%ED%8F%BC-Windows%20%7C%20macOS%20%7C%20Linux-334155?style=flat-square)](https://github.com/yschdxm/renpy-translator/releases)
[![Ren'Py 엔진](https://img.shields.io/badge/Ren'Py-7.x%20%7C%208.x-334155?style=flat-square)](https://www.renpy.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-334155?style=flat-square)](../../LICENSE)
[![Afdian](https://img.shields.io/badge/Afdian-%EA%B0%9C%EB%B0%9C%20%ED%9B%84%EC%9B%90-784bd1?style=flat-square&logo=afdian&logoColor=white)](https://ifdian.net/a/yschdxm)
[![Patreon](https://img.shields.io/badge/Patreon-FF424D?style=flat-square&logo=patreon&logoColor=white)](https://www.patreon.com/c/yschdxm)

<br>

[해결하는 문제](#이-도구가-필요한-이유) · [핵심 기능](#핵심-기능-개요) · [중국어 현지화 과정](#다섯-단계로-중국어-현지화-완료) · [빠른 다운로드](#빠른-시작) · [전체 사용 설명서](guide.md) · [개발 및 아키텍처](#개발-및-기술-아키텍처) · [개발 후원](#-개발-후원)

<br>

[简体中文](../../README.md) · [English](../en/README.md) · [繁體中文](../zh-Hant/README.md) · [日本語](../ja/README.md) · [한국어](../ko/README.md) · [Español](../es/README.md) · [Français](../fr/README.md) · [Deutsch](../de/README.md) · [Italiano](../it/README.md) · [Português](../pt/README.md) · [Nederlands](../nl/README.md)

[Svenska](../sv/README.md) · [Dansk](../da/README.md) · [Norsk](../no/README.md) · [Suomi](../fi/README.md) · [Polski](../pl/README.md) · [Čeština](../cs/README.md) · [Română](../ro/README.md) · [Magyar](../hu/README.md) · [Türkçe](../tr/README.md) · [Ελληνικά](../el/README.md)

[Русский](../ru/README.md) · [Українська](../uk/README.md) · [Български](../bg/README.md) · [Српски](../sr/README.md) · [العربية](../ar/README.md) · [فارسی](../fa/README.md) · [עברית](../he/README.md) · [اردو](../ur/README.md) · [हिन्दी](../hi/README.md) · [বাংলা](../bn/README.md)

[मराठी](../mr/README.md) · [தமிழ்](../ta/README.md) · [తెలుగు](../te/README.md) · [Tiếng Việt](../vi/README.md) · [Bahasa Indonesia](../id/README.md) · [Bahasa Melayu](../ms/README.md) · [Filipino](../fil/README.md) · [ไทย](../th/README.md) · [ខ្មែរ](../km/README.md) · [မြန်မာ](../my/README.md)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/hero-showcase-dark.webp">
  <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/hero-showcase.webp">
  <img src="../../.github/assets/hero-showcase.webp" alt="Ren'Py 게임 번역 도구 메인 소개 애니메이션" width="100%">
</picture>

</div>

**가져오기**　PC ZIP · macOS .app ZIP · Android APK (+ OBB / Split APK / RPA) · XAPK · APKS · ZIP (ZIP / APK + RPA)

**내보내기**　PC ZIP (Windows + Linux) · macOS .app ZIP · Android APK (실험적 기능)

Android ZIP의 압축을 모두 풀고 README.txt에 따라 APK를 설치하세요. 처음 실행할 때 폴더를 선택하거나 .rtdata 파일을 한꺼번에 선택하세요. 설치 안내와 앱 내 분할 파일 선택 메시지는 프로젝트의 번역 대상 언어로 표시됩니다. 시스템 파일 선택기는 기기 언어를 사용합니다.

- **원래 구조의 ZIP**　성공하면 같은 이름의 파일을 덮어씁니다.
- **플랫폼별 패키징**　플랫폼별 결과물을 배치마다 보관합니다.

<br>

## 이 도구가 필요한 이유

기존 방식으로 Ren'Py 비주얼 노벨을 중국어로 현지화하면 작업의 80%가 **압축 해제 오류, 몰입을 깨는 기계 번역, 버전 업데이트로 인한 재작업, 내보내기 중 비정상 종료**에 소모되곤 합니다. 이 도구는 현지화의 전 과정에서 실제로 겪는 문제를 중심으로 작업 흐름을 재설계했습니다.

| 기존 Ren'Py 중국어 현지화의 어려움 | Ren'Py 게임 번역 도구의 해결 방법 |
| :--- | :--- |
| **압축 해제와 환경 설정의 어려움**<br>`.rpa` 패키지, 소스 코드가 없는 `.rpyc`, 일치하지 않는 Ren'Py 7.x 및 8.x SDK 버전 | **폴더를 선택하거나 zip 파일을 끌어다 놓아 클릭 한 번으로 프로젝트 생성**. 엔진 버전을 감지하고 일치하는 SDK를 우선 다운로드하며 자동으로 압축을 풀고 디컴파일하므로 바로 사용할 수 있습니다. |
| **일관성 없는 기계 번역으로 인한 몰입 저하**<br>제멋대로 번역된 이름, 앞뒤가 맞지 않는 고유 명사, 서로 구별되지 않는 캐릭터 말투 | **문맥을 반영한 정교한 AI 번역**. 한 번의 호출로 인명을 번역하고 캐릭터의 성격과 말버릇을 분석해 프로필을 만듭니다. 용어집은 자동으로 쌓이며 각 배치에 필요한 용어를 정확히 넣어 토큰을 절약합니다. |
| **번역 누락과 내보내기 중 엔진 오류**<br>소스에서 `_()`로 감싸지 않은 버튼은 번역이 누락되고, 이스케이프하지 않은 `%`는 오류를 일으키며, 영어 글꼴이 하드코딩된 곳에는 네모가 표시됩니다. | **삽입 텍스트 스캔과 컴파일 오류를 자동 수정하는 패키지 생성**. 소스의 삽입 텍스트를 로컬에서 스캔하고 선택적으로 AI 검토를 실행합니다. 이스케이프되지 않은 `%`를 자동으로 처리하고 번역문 글꼴을 바꿉니다. 내보낼 때 SDK로 검증하고 컴파일 오류의 자동 수정을 시도합니다. |
| **게임이 업데이트되면 번역 작업이 수포로 돌아가는 문제**<br>제작자가 새 버전을 공개하면 기존 번역 수만 줄을 옮겨 맞추기가 어렵습니다. | **클릭 한 번으로 같은 위치에서 버전 업데이트**. 원문이 정확히 일치하는 기존 번역을 승계하고, 조금 바뀐 문장은 유사한 번역으로 미리 채운 뒤 검토표를 생성합니다. 업데이트가 실패하거나 취소되면 자동으로 이전 버전으로 되돌립니다. |
| **수만 줄 일괄 번역의 부담과 창을 닫으면 끊기는 작업**<br>인터페이스를 닫으면 작업이 중단되고, 한밤중 반값 API를 쓰려면 자리를 지켜야 하며, AI 도우미에게 작업을 맡기기도 어렵습니다. | **세 가지 인터페이스의 상주 서비스, 예약 작업, MCP 직접 연결**. 백그라운드 서비스는 시스템 트레이, 데스크톱 창, WebUI와 독립적으로 실행됩니다. 자정을 넘는 시간대에 일괄 작업을 예약하거나 Claude Code 및 Cursor를 연결해 직접 조작할 수 있습니다. |

---

## 핵심 기능 개요

프로젝트를 만들 때 중국어 간체와 번체를 포함한 41개 번역 대상을 선택할 수 있습니다. 프로젝트마다 하나의 대상이 고정됩니다. 같은 게임의 원본 백업으로 여러 번역본을 별도로 만들 수 있습니다. 인터페이스 언어는 시스템을 따르거나 직접 바꿀 수 있습니다. 프롬프트는 인터페이스 언어와 프로젝트의 번역 대상에 맞는 규칙을 불러옵니다. 기존 사용자 지정 템플릿은 처음 사용하기 전에 검토한 뒤 유지할 수 있습니다.

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/bento-features-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/bento-features.png">
    <img src="../../.github/assets/bento-features.png" alt="다섯 가지 핵심 기능" width="100%">
  </picture>
</div>

<br>

### 스토리 분기 지도 및 캐릭터 관계도 (실험 기능)

기본 번역 및 내보내기 과정 외에도 대규모 비주얼 노벨을 위한 두 가지 보조 시각화 화면을 제공합니다.

- **스토리 분기 지도**. 게임 스크립트를 정적 분석해 메뉴 선택지, 점프, 호출을 파악하고 동적 점프를 정적으로 복원합니다. AI가 장면마다 요약을 생성합니다. 장면 카드에는 썸네일과 번역 진행 상태를 나타내는 색이 표시됩니다(`녹색=번역 완료` / `노란색=일부 번역` / `회색=미번역`). 결말로 바로 이동하거나, 검색 결과에 해당하는 경로를 자동으로 펼치거나, 파일별로 필터링하거나, 변경 사항만 업데이트할 수 있습니다.
- **캐릭터 관계도**. AI가 전체 대사를 읽고 캐릭터의 진영과 관계를 추론합니다. 진영별 필터링, 동시 등장 연결선 표시 전환, 관계의 수동 추가·삭제·수정이 가능하며, AI가 관계를 다시 계산해도 수동으로 추가한 관계는 유지됩니다. 캐릭터 카드에는 스탠딩 일러스트에서 가져온 초상과 관계 목록이 표시됩니다.
- **엔진 렌더링 (실험 기능)**. 기본적으로 Pillow로 썸네일과 캐릭터 스탠딩 일러스트를 합성합니다. 기능을 켜면 게임 코드가 실행되므로 신뢰할 수 있는 게임에만 사용하세요. 프로그램은 해당 게임의 Ren'Py 엔진으로 샌드박스에서 장면을 재생하고 렌더링합니다. 실제 ATL 애니메이션, layeredimage를 사용한 레이어형 캐릭터 일러스트, CG를 지원합니다.

> [!WARNING]
> **실험 기능 안내**. 분기 지도는 스크립트 정적 분석과 AI 요약으로 생성되며, 캐릭터 관계도는 AI가 대사를 바탕으로 추론합니다. **검증이 완료되지 않아 실제 게임의 스토리나 캐릭터 관계와 완전히 일치한다고 보장할 수 없습니다**. 참고용이며 기본 번역과 내보내기 과정에 영향을 주지 않습니다.
> 엔진 렌더링은 특히 실험적인 기능입니다. 초기화 과정이 크게 커스터마이즈된 게임에서는 렌더링이 실패하거나 일부만 표시될 수 있습니다. 실패하면 오류를 명시적으로 표시하며 다른 방식으로 조용히 전환하지 않습니다. 언제든 설정을 꺼서 Pillow 합성 방식으로 돌아갈 수 있습니다.

<details>
<summary><b>📋 세부 기능 전체 목록 펼치기 (프로젝트 관리 / 번역 다듬기 / AI 모델 / 작업 진단)</b></summary>

<br>

- **프로젝트 관리**
  - 홈의 프로젝트 라이브러리에서 여러 프로젝트를 동시에 열고 각 프로젝트의 독립된 탭에서 작업할 수 있습니다. 두 프로젝트를 나란히 보려면 프로젝트 탭을 창 밖으로 끌거나 `Ctrl+Shift+M` 키를 누르세요. `Ctrl+Shift+Alt+M` 키를 누르면 현재 탭을 기본 창으로 되돌릴 수 있습니다.
  - 기본적으로 전역 모델을 사용합니다. 프로젝트의 ‘번역 모드’에서 다른 설정을 지정할 수 있습니다. 지정한 설정을 삭제하면 새 요청을 보내기 전에 다시 선택하세요.
  - 프로젝트 탭을 다른 창의 탭 표시줄로 끌어 옮길 수 있습니다. 보조 창의 마지막 탭을 옮기거나 닫으면 해당 창이 자동으로 닫힙니다. 로컬에서는 초안이 자동 저장되며 저장을 눌러야 프로젝트에 반영됩니다.
  - 프로젝트를 업데이트하거나 이름을 변경하거나 삭제하기 전에 변경 사항을 저장하고 해당 프로젝트 탭을 닫으세요.
  - 게임 폴더나 zip 파일에서 클릭 한 번으로 프로젝트를 생성하고 `.rpa`를 자동으로 풀고 `.rpyc`를 디컴파일합니다. rpyc만 있는 게임에만 `unrpyc`가 필요합니다.
  - Ren'Py 8.x와 7.x 엔진을 모두 자동으로 감지하고 정확히 일치하는 SDK를 찾습니다. 설치되어 있지 않으면 자동으로 다운로드하며, 정확히 일치하는 SDK를 구할 수 없으면 같은 메이저 버전의 최신 SDK를 사용하고 작업 로그에 표시합니다.
  - 게임에 대상 언어의 번역본이 포함되어 있는지 자동 감지하고 처리 방법을 팝업으로 안내해 SDK 템플릿과 중복으로 가져오는 일을 방지합니다.
  - 프로젝트 전체를 패키지로 내보내고 가져올 수 있습니다. 대상 언어가 같은 프로젝트 간에는 원문을 대조해 번역을 재사용할 수 있고, 충돌은 항목별로 비교할 수 있습니다.
- **인명 번역 및 캐릭터 분석**
  - `DynamicCharacter`와 플레이어가 이름을 바꿀 수 있는 자리표시자를 포함해 캐릭터 정의를 자동 추출합니다.
  - 입력란을 비워 둘 때 쓰는 기본 이름을 감지하면 기본 이름만 번역하고 플레이어가 입력한 이름은 그대로 표시합니다.
  - AI를 한 번 호출해 인명 번역과 성격, 말투, 번역 제안 분석을 함께 처리합니다. 대사가 너무 길면 자동으로 나누고, 모델의 컨텍스트 창에 맞춰 배치 크기를 동적으로 계산합니다.
- **문자열 및 대사의 정교한 번역과 교정**
  - 검색, 상태 필터(전체 / 미번역 / 번역 완료 / 실패), 페이지 이동, 정렬, 캐릭터별 필터를 지원합니다.
  - 여러 줄 편집 창에서 번역문을 다듬고, 필터 범위를 미리 본 뒤 일괄 바꿀 수 있습니다. 선택한 여러 항목이나 단일 행의 번역문을 지우고 미번역 상태로 되돌릴 수 있습니다.
  - 단일 항목, 선택한 항목, 현재 페이지, 미번역 전체, 현재 필터 결과 또는 지정한 캐릭터 등 번역 범위를 선택할 수 있습니다. 시작 전에 범위를 확인해야 하며, 진행 중에는 언제든 중지할 수 있습니다.
  - 세 가지 번역 모드(모든 기능을 쓰는 심층 모드, 용어·인명·제안을 포함하는 경량 모드, 일괄 처리 전용 모드)를 클릭 한 번으로 전환하고 세부 문맥 옵션 다섯 가지를 조정할 수 있습니다.
  - 스타일 가이드를 직접 작성하거나 AI가 대사 표본을 바탕으로 생성하도록 할 수 있습니다. 용어집에서 용어를 추가·삭제·수정하고 추출 출처를 확인하고 등록 방식별로 필터링할 수 있습니다.
  - 삽입 텍스트를 추출할 때 화면에 표시할 고정 문자열이 어떻게 전달되는지 추적할 수 있습니다. 소스 코드의 앞뒤 맥락을 검토한 뒤 확정한 항목을 번역 테이블에 추가합니다.
- **게임 내보내기**
  - 클릭 한 번으로 대사와 문자열 번역문을 채우고, 캐릭터 이름을 덮어쓰는 `translate python` 블록을 기록하며, `font_replacement_map`을 포함한 번역용 글꼴 설정과 언어 선택 진입점을 삽입합니다.
  - Ren'Py의 `%` 서식 처리에서 발생하기 쉬운 오류를 자동으로 방지합니다. 이스케이프되지 않은 `%`를 이스케이프하고 `strftime`과 `%(name)s`는 그대로 둡니다.
  - 디컴파일로 생성한 `.rpy`를 자동으로 제거하고 내보낸 게임은 원본 스크립트 바이트코드로 실행합니다. 구버전 프로젝트에 원본 바이트코드 백업이 없으면 내보내기 패키지에 SDK로 다시 컴파일한 바이트코드가 포함됩니다. 내보내기 화면과 작업 로그에 이 사실이 표시됩니다.
- **AI 모델 설정**
  - OpenAI 호환 인터페이스와 Anthropic Messages 등의 프로토콜을 지원합니다(DeepSeek, GPT, Claude, OpenRouter, OpenCode Go 등). 언제든 설정을 전환할 수 있고 현재 작업을 중단하지 않고 즉시 적용되며, 연결 테스트 기능도 제공합니다.
  - 추론 모드에는 기본값 따르기, 켜기, 끄기의 세 가지 상태가 있습니다. DeepSeek V4, GLM, Doubao 등의 동일한 형식의 thinking 매개변수와 호환됩니다. 온도를 비워 두면 해당 매개변수를 보내지 않습니다.
  - OpenCode Go(`opencode.ai`)에 고정 세션 헤더 `x-opencode-session`을 자동으로 넣습니다.
  - 환경설정에서 앱 정보를 보고 GitHub Releases의 업데이트를 직접 확인할 수 있습니다. 시작할 때 백그라운드에서 자동으로 확인할 수도 있습니다.
- **작업 시스템 및 진단**
  - 장시간 작업은 백그라운드에서 지속되며 SSE 로그를 실시간으로 표시합니다. 홈 사이드바에서 작업 센터를 열고 탭 표시줄에서 테마를 바꿀 수 있습니다. 프로젝트에는 작업 패널, 상태 표시줄, 실행 배지가 있습니다. 새로 고침하거나 다시 시작하면 자동으로 재연결해 이벤트를 다시 표시합니다.
  - 홈으로 돌아가거나 프로젝트 탭을 닫아도 백그라운드 작업은 계속됩니다.
  - 진행 표시줄 아래 로그에는 단계, 배치, 결과가 시간과 함께 표시됩니다. 실행 중인 작업과 충돌하는 새 작업이나 일반 편집은 거부됩니다. 모델이 번역하는 동안에도 번역문을 직접 저장할 수 있습니다. 해당 번역문을 일괄 삭제하는 등 데이터가 손실되는 작업은 차단됩니다. 진행 중인 작업이 끝나면 다시 시도하세요.
  - 15가지 작업을 예약할 수 있습니다. 삽입 텍스트 자동 검사는 로컬 규칙만 사용하며 모델을 호출하거나 확인을 요청하지 않습니다. 원본 게임 백업 검증은 대상 프로젝트에 이미 연결된 백업만 확인합니다.
  - 대화형 작업은 기존 번역 감지나 삽입 텍스트 검토 등에서 사용자의 확인을 기다리며 일시 중단할 수 있습니다. 페이지를 새로 고치면 대화 상자가 자동으로 다시 열립니다.
  - 번역 작업에서 「현재 배치 완료 후 중지」 또는 「즉시 중단」을 선택할 수 있습니다. 재시도는 원래 작업에서 범위를 확인할 수 있는 미완료 항목만 처리합니다.
  - 대사나 UI 텍스트를 일괄 번역할 때 응답 스트림이 끊기면 자동으로 재시도합니다. 요청당 최초 시도를 포함해 최대 3회까지 시도하며 중복 과금될 수 있습니다. 첫 응답이나 후속 출력을 기다리다 시간이 초과되면 작업이 중지됩니다.
  - 사용량 통계에서 모델, 토큰 유형, 프로젝트별 추세를 보고 시간대별 요금을 설정하거나 과거 비용을 다시 계산할 수 있습니다. 세부 정보는 요청 로그에서 확인할 수 있습니다. 애플리케이션 로그는 키워드, 수준, 모듈별로 필터링할 수 있으며 기본적으로 30일간 보존됩니다.
  - **홈 → 설정 → 사용량 통계 → 할당량 및 예산 · 로컬 접속 전용** 예산 경고는 알림만 보냅니다. 엄격한 예산 관리는 잔액이 부족하거나 단가가 없거나 청구 상한이 확인되지 않은 요청을 차단합니다.

</details>

---

## 다섯 단계로 중국어 현지화 완료

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/workflow-pipeline-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/workflow-pipeline.png">
    <img src="../../.github/assets/workflow-pipeline.png" alt="다섯 단계로 구성된 완전 자동 중국어 현지화 과정" width="100%">
  </picture>
</div>

<br>

> [!TIP]
> 인터페이스 둘러보기, 매개변수 세부 조정, 삽입 텍스트 검토 과정, MCP 클라이언트 설정은 그림이 포함된 전체 [**사용 설명서**](guide.md)를 참고하세요.

---

## 빠른 시작

### 1. 다운로드 및 설치

[**Releases 페이지**](https://github.com/yschdxm/renpy-translator/releases)에서 운영체제에 맞는 설치 패키지나 포터블 버전을 다운로드하세요.

| 플랫폼 | 권장 형식 | 설명 |
| :--- | :--- | :--- |
| **Windows** | `*-setup-*-windows.exe` / `*-portable.zip` | 설치 패키지는 관리자 권한이 필요 없으며 디컴파일 환경을 포함합니다. 포터블 버전은 압축을 풀면 바로 사용할 수 있습니다. |
| **macOS** | `*.dmg` | 네이티브 `.app` 패키지 (아키텍처는 배포 패키지 참고) |
| **Linux** | `.deb` / `.rpm` / `.AppImage` / `.tar.gz` | `x86_64` 및 `ARM64` 두 아키텍처 제공 |

### 2. 세 단계로 시작하기

홈에서 프로젝트를 관리하고 모델을 설정하며 사용량과 앱 로그를 확인할 수 있습니다.

1. **앱 실행**. 실행하면 시스템 트레이에서 Ren'Py 번역기로 상주합니다. 트레이 아이콘을 마우스 오른쪽 버튼으로 클릭하여 `화면 열기`, `브라우저에서 열기`, `서비스 종료`를 선택할 수 있습니다. WebUI의 기본 주소는 `http://localhost:7861`입니다. **환경설정 → LAN 서비스** · 기본적으로 꺼져 있습니다. 켜면 HTTPS로 접속합니다.
   로컬 서비스는 기본적으로 7861번 포트를, LAN 서비스는 7862번 포트를 먼저 시도합니다. 우선 포트를 이미 사용 중이거나 시스템에서 예약한 경우 해당 서비스가 자동으로 빈 포트를 선택하고 원래 주소와 실제 사용 주소를 함께 표시합니다. 설정은 그대로 유지되며 다음에 서비스를 시작할 때도 원래 포트를 먼저 시도합니다.
   현재 HTTPS 주소는 LAN 서비스 설정에서 확인하세요. MCP는 로컬 서비스가 실제로 사용하는 포트를 따릅니다. 주소가 바뀌면 설정에서 새 MCP URL을 한 번의 클릭으로 복사해 외부 클라이언트의 URL을 업데이트하세요.
2. **AI 모델 설정**. 모델 설정에서 제공업체나 사용자 지정 OpenAI 호환 인터페이스(DeepSeek, Claude, GPT, OpenRouter, OpenCode Go 등)를 추가하세요. 컨텍스트 창과 최대 출력 길이를 확인하고 연결 테스트를 누른 뒤 저장하고 활성화하세요.
3. **게임을 가져와 번역 시작**. 프로젝트 관리에서 게임 폴더를 선택하거나 `.zip` 파일을 끌어다 놓거나 원본 게임 백업을 사용한 뒤 대상 언어를 선택하세요. 프로젝트를 만들 때 필요에 따라 맞는 Ren'Py SDK를 다운로드합니다. 경로 설정에서 미리 직접 다운로드할 수도 있습니다.

<details>
<summary><b>📁 데이터 폴더 이전 및 rpyc 전용 게임의 디컴파일 의존성 안내</b></summary>

<br>

#### 데이터 폴더
- **포터블 버전**. 지정된 경로가 없고 해당 폴더에 쓰기 권한이 있으면 데이터는 기본적으로 실행 파일과 같은 폴더에 저장됩니다. 업데이트 전에 실제 경로를 확인하고 서비스를 종료한 뒤 전체 백업을 다른 위치에 저장하세요.
- **설치 버전**. Windows 설치 마법사는 기본적으로 `%LOCALAPPDATA%\renpy-translator`를 사용합니다. 설치 마법사나 앱의 경로 설정 → 데이터 폴더에서 변경할 수 있습니다. 앱에서 이전하기 전에 이전 폴더, 새 폴더, 설치 폴더의 외부에 백업을 저장하세요. 설치 패키지를 다시 실행하면 기존 버전을 자동으로 감지하며 데이터 폴더를 유지한 채 **같은 경로에서 업데이트**하거나 새로 설치할 수 있습니다. 설치 언어를 직접 선택할 수 있습니다. 처음에는 Windows 표시 언어가 기본값이며 지원되지 않으면 영어를 사용합니다. 업데이트 시 이전 선택이 기본값이 되며 제거 시 설치 언어를 사용합니다. Windows에서 제거할 때는 기본적으로 데이터가 유지됩니다. 대화형 제거 시 표시된 폴더의 앱 데이터(프로젝트와 로컬 백업 포함)를 확인 후 삭제할 수 있습니다. 자동 제거 시에는 항상 데이터가 유지됩니다.

#### 디컴파일 의존성 (소스 코드 없이 rpyc만 있는 게임에만 필요)
- Windows 설치 패키지와 포터블 ZIP에는 `unrpyc`와 `python-embed`가 함께 들어 있습니다. 대응하는 소스 코드가 없는 `.rpyc`가 감지될 때만 사용합니다.
- 개발 환경이나 구성 요소가 없는 구형 Windows 포터블 패키지에서는 [unrpyc v2.0.4](https://github.com/CensoredUsername/unrpyc/releases/tag/v2.0.4)의 소스 코드를 다운로드해 압축을 풀고 폴더 이름을 `tools/unrpyc/`로 바꾸세요. 패키지로 묶인 실행 환경에서는 [python-3.12-embed-amd64.zip](https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip)도 `tools/python-embed/`에 압축을 풀어야 합니다. 구성하지 않은 상태에서 rpyc만 있는 게임을 가져오면 프로젝트 생성 단계에서 설치 방법을 명확히 안내합니다.

</details>

---

## 개발 및 기술 아키텍처

기여하기 전에 [개발 안내](../../CONTRIBUTING.md)를 읽으세요. 격리된 실행, 각 폴더의 역할, [프런트엔드와 UI](../../contributing/ui.md), [테스트 매트릭스](../../contributing/testing.md), [커밋과 릴리스](../../contributing/delivery.md)를 다룹니다.

**기술 스택**. 백엔드는 `FastAPI + SSE + SQLite (Python 3.12)`, 프런트엔드는 `Vue 3 + TypeScript + Naive UI + Pinia`를 사용하며, `pywebview + pystray`로 시스템 트레이, 데스크톱 창, 브라우저 WebUI의 세 가지 인터페이스를 제공합니다.

<details>
<summary><b>🛠️ 소스 코드로 실행 및 테스트</b></summary>

<br>

```bash
git clone https://github.com/yschdxm/renpy-translator.git
cd renpy-translator
uv sync
cd web && npm ci && npm run build && cd ..
uv run python run.py
```

**실행 모드** (WebUI의 기본 주소는 `http://localhost:7861`이며, 환경 변수 `PORT`로 바꿀 수 있습니다. 프런트엔드를 수정한 뒤 `web/`에서 `npm run build`를 다시 실행하세요).

```bash
uv run python run.py              # 트레이 모드 (기본값, 인터페이스가 자동으로 열리며 개발 중에는 로그 콘솔을 표시)
uv run python run.py --mode gui   # 데스크톱 창만 열기 (창을 닫으면 인터페이스가 종료되고 서비스는 백그라운드에 유지)
uv run python run.py --mode web   # 브라우저만 열기
uv run python run.py --mode server # 포그라운드 서비스 (디버깅용)
uv run python run.py --mode stop  # 백그라운드 서비스 중지
```

**테스트 실행**

```bash
uv run --locked python -m pytest -q
npm --prefix web run test:coverage
npm --prefix web run build
uv run --locked python scripts/smoke.py --layout
```

</details>

<details>
<summary><b>📦 크로스 플랫폼 패키징 및 CI 릴리스</b></summary>

<br>

PyInstaller는 크로스 컴파일을 지원하지 않습니다. GitHub Actions(`.github/workflows/build.yml`)는 `v*` 태그를 푸시하거나 수동으로 트리거하면 플랫폼 매트릭스에 따라 자동으로 빌드합니다.

```text
renpy-translator-setup-<ver>-windows.exe          Windows 설치 패키지 (Inno Setup)
renpy-translator-<ver>-windows-portable.zip       Windows 무설치 버전
renpy-translator-<ver>-macos.dmg                  macOS (.app 패키지, 아키텍처는 배포 패키지 참고)
renpy-translator-<ver>-linux-amd64.deb            Debian / Ubuntu（x86_64）
renpy-translator-<ver>-linux-arm64.deb            Debian / Ubuntu（ARM64）
renpy-translator-<ver>-linux-amd64.rpm            Fedora / RHEL / openSUSE（x86_64）
renpy-translator-<ver>-linux-arm64.rpm            Fedora / RHEL / openSUSE（ARM64）
renpy-translator-<ver>-linux-x86_64.AppImage      Linux 범용 무설치 버전 (x86_64)
renpy-translator-<ver>-linux-aarch64.AppImage     Linux 범용 무설치 버전 (ARM64)
renpy-translator-<ver>-linux-amd64.tar.gz         Linux 포터블 버전 (x86_64)
renpy-translator-<ver>-linux-arm64.tar.gz         Linux 포터블 버전 (ARM64)
```

> 버전 번호는 태그에서 자동으로 가져옵니다(예를 들어 `v0.3.0`을 푸시하면 `0.3.0` 사용). 수동으로 트리거한 테스트 빌드는 `dev`를 자리표시자로 사용합니다.

**로컬 빌드 (Windows)**

깨끗한 빌드 작업 공간에서 `staging/tools/unrpyc`와 `staging/tools/python-embed`를 준비하세요. 사용자 프로젝트, 설정 또는 로그가 이미 들어 있는 포터블 폴더에서 패키징하지 마세요. 먼저 설치 패키지를 만들고 포터블 ZIP에 분석 구성 요소를 추가하세요. 의존성 준비 전체 과정과 크로스 플랫폼 단계는 [빌드 워크플로](../../.github/workflows/build.yml)를 참고하세요.

```powershell
npm --prefix web run build
uv run --locked python installer/make_icon.py
uv run --locked python -m PyInstaller renpy-translator.spec
ISCC.exe installer\renpy-translator.iss
Copy-Item -LiteralPath staging\tools -Destination dist\renpy-translator\tools -Recurse -ErrorAction Stop
Compress-Archive -Path dist\renpy-translator -DestinationPath dist\renpy-translator-dev-windows-portable.zip
uv run --locked python scripts/smoke.py --portable-zip dist/renpy-translator-dev-windows-portable.zip --layout
```

**Linux 데스크톱 창 의존성**. `python3-gi gir1.2-webkit2-4.1 gir1.2-appindicator3-0.1`(`.deb` 및 `.rpm` 패키지에는 자동 설치되도록 선언되어 있습니다. 데스크톱 의존성이 없으면 포그라운드 서비스와 브라우저를 사용할 수 있습니다).

</details>

<details>
<summary><b>🏗️ 핵심 설계, 프로젝트 폴더 트리 및 데이터베이스 테이블 구조</b></summary>

<br>

#### 핵심 설계
- **프런트엔드와 백엔드 분리** · FastAPI REST + SSE. 각 창은 하나의 SSE 연결로 작업 진행 상황과 모델 출력을 실시간으로 표시합니다. 다시 연결하면 저장된 기록을 복원하며 모델 요청을 다시 보내지 않습니다.
- **시스템 트레이 상주**. 서비스, 데스크톱 창과 브라우저는 각각 별도 프로세스로 동작합니다. 모든 인터페이스를 닫아도 백그라운드 작업은 계속됩니다.
- **작업 영속화**. 작업과 이벤트 스트림을 `data/app.db`에 기록하며 새로 고침 후 재연결할 때 이벤트를 자동으로 다시 보여 줍니다. 서로 충돌하는 작업은 동시에 실행할 수 없습니다. 취소 상태는 일관되게 정규화해 `cancelled`를 `failed`로 잘못 표시하지 않습니다.
- **SQLite 격리**. 프로젝트마다 독립적인 `project.db`를 씁니다. WAL 모드와 인스턴스별 재진입 잠금으로 동시 읽기와 쓰기를 직렬화하고, 번역문을 항목별로 저장합니다.
- **오류 진단**. 인터페이스에 오류를 표시하고 애플리케이션 로그에 민감한 정보를 가린 문맥을 기록합니다. 필요하면 진단 패키지를 내보낼 수 있습니다.
- **데이터 루트 결정**. `rt_home`의 우선순위는 `RT_HOME` → 플랫폼 포인터 → 프로그램 옆 포인터 → 쓰기 가능한 포터블 폴더 또는 플랫폼 데이터 폴더입니다.

#### 프로젝트 구조

```text
renpy-translator/
├── run.py                     # 통합 진입점 (tray/gui/web/server/stop)
├── renpy-translator.spec      # PyInstaller 패키징 설정 (지연 로딩 목록 주석 포함)
├── installer/                 # Inno 스크립트 / RPM spec / desktop / 아이콘 생성
├── .github/workflows/         # 크로스 플랫폼 CI 빌드 (스모크 테스트에 health/deep 지연 로딩 의존성 확인 포함)
├── tests/                     # pytest 테스트 (내보내기 오류 복구, 배치 재시도, 이전 전 점검)
├── server/                    # FastAPI 백엔드
│   ├── app.py / state.py / appdb.py / deps.py / errors.py / version.py
│   ├── jobs/                  # 작업 기록, 진행 알림, 확인, 취소 및 상호 배제
│   ├── mcp_service/           # MCP 연결 계층 (Streamable HTTP @ /mcp 및 선별·전체 도구)
│   └── api/                   # REST 라우트 (session/projects/texts/names/embedded/export/configs/graph/scheduled/mcp/jobs/logs/system)
├── web/                       # Vue 3 + Vite + TS + Naive UI 프런트엔드
│   └── src/{api,stores,pages,components,composables}/
├── src/                       # UI와 독립적인 순수 로직 코어
│   ├── db/                    # 프로젝트 데이터베이스 (기본 테이블 및 콘텐츠, 캐릭터, 용어, 삽입 텍스트, 업데이트, 지도 등의 저장소)
│   ├── database.py            # db 패키지 퍼사드 (from db import ProjectDatabase)
│   ├── translator.py          # AI 번역 퍼사드 (배치, 단일 항목, 인명, 분석)
│   ├── llm_client.py          # OpenAI 호환 클라이언트 (재시도 및 오류 분류)
│   ├── prompts.py / prompt_data.py   # 프롬프트 템플릿과 정적 참고 데이터
│   ├── token_budget.py        # 통합 토큰 예산 계산 (배치, 문맥, 출력 한도)
│   ├── translation_service.py # 번역 오케스트레이션 (배치 구성, 문맥, DB 저장)
│   ├── renpy_parser.py / rpa_extractor.py / rpyc_decompiler.py / tl_parser.py
│   ├── flow_parser.py         # 스토리 흐름 정적 분석 (분기, 장면 및 동적 점프 복원, 실험 기능)
│   ├── scene_builder.py / scene_composer.py   # 스토리 지도 생성 및 Pillow를 이용한 장면 썸네일 합성
│   ├── render_sandbox.py      # Ren'Py 엔진 렌더링 샌드박스 (특히 실험적인 기능)
│   ├── ai_screener.py         # 삽입 텍스트 AI 검토
│   ├── source_tree.py         # 소스 트리 캐시 (사전 선별과 정밀 판정에서 I/O 재사용)
│   ├── embedded_strings.py    # 삽입 텍스트 추출 및 표시
│   ├── rt_home.py             # 데이터 루트 결정
│   ├── proc_registry.py       # 하위 프로세스 레지스트리 (종료 시 전체 프로세스 트리를 정리해 고아 프로세스 방지)
│   ├── services/              # 서비스 계층 (프로젝트 생성, 업데이트, 내보내기, 인명, 삽입 텍스트, 스토리 지도와 관계도 및 game_pipeline 공용 오케스트레이션)
│   └── project_manager.py / config_manager.py / logger.py / sdk_manager.py
└── data/  projects/  config/  fonts/  logs/  exports/  tools/  backups/   # 사용자 데이터 (버전 관리에서 제외)
```

#### 데이터베이스 테이블 구조

| 테이블 | 설명 |
| :--- | :--- |
| `project_meta` | 프로젝트 메타데이터 (키-값 쌍) |
| `dialogues` | 대사 번역 (소속 label 포함) |
| `ui_texts` | UI 문자열 번역 |
| `characters` | 캐릭터 정보 (인명, 프로필, 대사 수, 기본 키는 `id`) |
| `glossary` | 용어집 |
| `embedded_candidates` | 삽입 텍스트 후보 (AI 판정 영속화) |
| `story_nodes` / `story_edges` | 스토리 지도의 장면 노드와 점프 연결선 (실험 기능) |
| `story_scenes` / `story_scene_edges` | 장면 카드, 썸네일 후보 및 소속 정보 (실험 기능) |
| `char_relations` / `char_avatars` | 캐릭터 관계 및 스탠딩 일러스트에서 가져온 초상 (실험 기능) |
| `data/app.db: jobs / job_events / settings` | 작업 / 이벤트 스트림 / 전역 설정 |
| `data/app.db: scheduled_tasks / api_log_entries / api_usage_daily` | 예약 작업 / LLM 호출 추적 / 일일 사용량 |

</details>

---

## 감사의 말, 라이선스 및 준수 선언

이 프로젝트는 **MIT 라이선스**로 배포됩니다([LICENSE](../../LICENSE) 참조). 다음 오픈 소스 프로젝트에 특히 감사드립니다.

- **[Ren'Py](https://github.com/renpy/renpy)**([공식 사이트](https://www.renpy.org/)). 이 도구는 해당 SDK로 번역 템플릿을 생성하고, 해당 엔진으로 내보낸 게임을 실행합니다. 주로 MIT 라이선스를 적용하며 일부 LGPL 구성 요소를 포함합니다. 저작권은 Tom Rothamel과 기여자에게 있습니다. 이 도구는 SDK를 배포하지 않고 앱에서 공식 사이트의 다운로드 방법을 안내합니다.
- **[unrpyc](https://github.com/CensoredUsername/unrpyc)**. `.rpyc` 디컴파일러(MIT 라이선스, Copyright © 2012-2024 Yuri K. Schlesner, CensoredUsername, Jackmcbarn)입니다. 배포 패키지의 `tools/unrpyc/LICENSE`에 전체 라이선스 문구가 포함되어 있습니다.
- **Python Embeddable Package**(PSF 라이선스, `tools/python-embed/LICENSE.txt`). 패키지로 묶인 실행 환경에서 디컴파일 하위 프로세스에 사용되며 Windows 배포 패키지에만 포함됩니다.

> [!CAUTION]
> **사용 전에 반드시 확인하세요**
> 1. 이 도구는 **학습, 연구, 개인적 사용**에만 사용할 수 있습니다. 법적으로 권리를 보유하거나 원저작자의 명시적 허가를 받은 게임만 번역하고, 권리를 침해하는 배포나 상업적 용도로 사용하지 마세요.
> 2. 번역하거나 버전을 업데이트하기 전에 원본 게임 파일을 백업하는 것이 좋습니다.
> 3. 이 도구를 사용하면 아래 면책 조항 전문을 읽고 동의한 것으로 간주되며, 사용에 따른 법적 책임과 사용상의 책임을 스스로 부담합니다.

<details>
<summary><b>📜 면책 조항 전문 펼치기 (법적 조항 9개)</b></summary>

<br>

#### 1. 도구의 용도
이 도구(Ren'Py 게임 번역 도구)는 **학습, 연구, 개인적 사용**에만 사용할 수 있습니다. 사용자가 **법적 권리를 보유한** 게임 또는 **원저작자의 명시적 허가를 받은** 게임의 번역을 돕기 위해 설계되었습니다.

#### 2. 사용자의 책임
이 도구를 사용하는 사람은 다음 사항을 지켜야 합니다.
- **현지 법령 준수**. 사용 방식이 거주 국가나 지역의 법령에 맞는지 확인해야 합니다.
- **지식재산권 존중**. 법적 권리를 보유하거나 허가를 받은 게임만 번역해야 합니다.
- **적법한 허가 취득**. 어떤 게임이든 번역 전에 원저작자 또는 저작권자의 명시적 허가를 받았는지 확인해야 합니다.
- **사용 책임 부담**. 사용자는 이 도구를 사용하여 발생하는 모든 결과에 대해 전적으로 책임을 집니다.

#### 3. 법령 준수
아래 사항에 적용되는 규정은 국가 및 지역마다 다를 수 있습니다.
- **저작권법**. 번역권은 저작권의 일부이며, 허가를 받지 않은 번역은 권리 침해에 해당할 수 있습니다.
- **콘텐츠 관련 법규**. 디지털 콘텐츠의 배포에 관한 규정은 국가마다 다릅니다.
- **디지털 저작권**. DMCA 등의 법률은 디지털 콘텐츠에 대한 별도 규정을 두고 있습니다.
- **수출 통제**. 일부 콘텐츠는 수출 통제 법규의 제한을 받을 수 있습니다.

**사용자는 거주 지역의 관련 법령을 파악하고 준수할 책임이 있습니다.**

#### 4. 개발자 면책
이 도구의 개발자에게는 다음 조건이 적용됩니다.
- 어떠한 게임 콘텐츠도 **제작, 저장 또는 유포하지 않습니다**.
- **어떤 형태의 권리 침해도 조장하거나 지원하지 않습니다.**
- **사용자의 도구 사용 행위에 대해 어떠한 법적 책임도 부담하지 않습니다.**
- **도구 사용으로 인한 직접적 또는 간접적 손실에 대해 책임지지 않습니다.**
- **언제든 이 도구를 수정, 업데이트 또는 종료할 권리를 보유합니다.**

#### 5. 저작권 고지
- Ren'Py 엔진의 저작권은 [Tom Rothamel](https://www.renpy.org/)에 있습니다.
- 이 도구는 번역을 보조하며, 어떤 게임의 저작권도 보유하지 않습니다.
- 번역된 게임의 저작권은 원저작자에게 있습니다.
- 사용자는 원저작자의 지식재산권과 작업의 성과를 존중해야 합니다.

#### 6. 금지 행위
다음과 같은 목적의 사용은 엄격히 금지됩니다.
- 저작권으로 보호되는 저작물을 허가 없이 번역하는 행위
- 허가받지 않은 번역물을 배포하는 행위
- 타인의 지식재산권을 침해하는 행위
- 불법 콘텐츠를 유포하는 행위
- 그 밖의 모든 불법 행위

#### 7. 면책 조항
**이 도구는 명시적이거나 묵시적인 보증 없이 ‘있는 그대로’ 제공됩니다. 개발자는 어떠한 경우에도 다음 사항에 책임지지 않습니다.**
- 직접 손해, 간접 손해, 부수적 손해, 특별 손해, 징벌적 손해 또는 결과적 손해
- 현지 법률 위반으로 인한 모든 결과
- 저작권 침해로 인한 모든 청구

#### 8. 사용에 따른 동의
이 도구를 사용하면 다음에 동의한 것으로 간주됩니다.
- 이 면책 조항의 모든 내용을 읽고 이해했으며 동의했습니다.
- 거주 지역에서 이 도구를 사용하는 것이 허용됨을 확인했습니다.
- 적용되는 모든 법령을 준수할 것을 약속합니다.

#### 9. 준거법
이 면책 조항의 해석 및 집행에는 개발자가 소재한 지역의 법률이 적용됩니다. 모든 분쟁은 우호적인 협의를 통해 해결해야 합니다.

*마지막 안내. 게임 개발자의 작업을 존중하고 정품 게임을 지원해 주세요. 현지 법령과 지식재산권을 존중해 주세요. 이 도구는 학습과 연구용이며 상업적 목적으로 사용하지 마세요.*

</details>

---

## 💝 개발 후원

이 도구는 무료 오픈 소스입니다. 서드파티 모델을 사용하면 비용이 발생할 수 있습니다. 중국어 현지화 시간을 크게 절약했다면 **Star**를 눌러 주시거나 아래 방법으로 개발자에게 커피 한 잔을 후원해 주세요. 후원금은 이후 기능 업데이트와 오류 수정에 사용됩니다.

<div align="center">

<a href="https://whale-star.whale-star.workers.dev/">
  <img src="https://whale-star.whale-star.workers.dev/?repo=yschdxm/renpy-translator" alt="Star를 눌러 주세요!" width="660">
</a>

<sub>🐳 후원 이미지는 <a href="https://github.com/yschdxm/whale-star"><strong>whale-star</strong></a>에서 제공됩니다. GitHub Star 수에 따라 자동으로 등급이 올라가는 뚱뚱한 물고기 README 응원 이미지 서비스인 Whale Star입니다. 자신의 저장소에도 달아 보세요!</sub>

<br><br>

<a href="https://ifdian.net/a/yschdxm"><img width="660" src="https://raw.githubusercontent.com/yschdxm/renpy-translator/sponsors/sponsors.svg" alt="♥ Afdian"></a>
<br>
<a href="https://www.patreon.com/c/yschdxm"><img width="660" src="https://raw.githubusercontent.com/yschdxm/renpy-translator/sponsors/patreon.svg" alt="Patreon"></a>

<br>

<a href="https://ifdian.net/a/yschdxm"><img width="200" src="https://pic1.afdiancdn.com/static/img/welcome/button-sponsorme.png" alt="Afdian에서 후원하기"></a>
<a href="https://www.patreon.com/c/yschdxm"><img width="200" src="https://img.shields.io/badge/Patreon-FF424D?style=for-the-badge&logo=patreon&logoColor=white" alt="Patreon"></a>

<br>

| Alipay | WeChat Pay |
| :---: | :---: |
| <img src="../../.github/assets/alipay.png" alt="Alipay 결제 수신 코드" height="320"> | <img src="../../.github/assets/wechat-pay.png" alt="WeChat Pay 결제 수신 코드" height="320"> |

</div>
