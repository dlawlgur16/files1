# Vertex AI - Gemini → Veo 3.1 비디오 생성 파이프라인

## 🔧 Vertex AI 설정

### 1. Google Cloud 프로젝트 생성
1. [Google Cloud Console](https://console.cloud.google.com/) 접속
2. 새 프로젝트 생성 또는 기존 프로젝트 선택
3. 프로젝트 ID 확인 (예: `my-video-project`)

### 2. API 활성화
다음 API들을 활성화해야 합니다:
```
- Vertex AI API
- Cloud Storage API
```

[API 라이브러리](https://console.cloud.google.com/apis/library)에서 활성화

### 3. 인증 설정

#### 방법 A: gcloud CLI 사용 (권장)
```bash
# gcloud 설치 후
gcloud auth application-default login
gcloud config set project YOUR_PROJECT_ID
```

#### 방법 B: 서비스 계정 키 사용
```bash
export GOOGLE_APPLICATION_CREDENTIALS="/path/to/service-account-key.json"
```

### 4. Python 패키지 설치
```bash
pip install google-cloud-aiplatform --break-system-packages
```

### 5. 환경변수 설정
```bash
export GOOGLE_CLOUD_PROJECT="your-project-id"
export GOOGLE_CLOUD_LOCATION="us-central1"  # 또는 다른 리전
```

## 🚀 실행 방법

```bash
python vertex_video_pipeline.py
```

## 📍 리전 선택

Veo 모델이 지원되는 리전:
- `us-central1` (미국 중부)
- `europe-west4` (유럽 네덜란드)
- `asia-southeast1` (싱가포르)

## ⚠️ 중요 사항

### Veo 3.1 접근 권한
- Veo 모델은 현재 **제한적으로 제공**됩니다
- [Vertex AI Veo 대기자 명단](https://cloud.google.com/vertex-ai/generative-ai/docs/image/overview) 신청 필요
- 접근 권한이 없으면 오류가 발생할 수 있습니다

### 비용
- Vertex AI 사용 시 요금이 부과됩니다
- [가격 정보](https://cloud.google.com/vertex-ai/pricing)

### 할당량
- 프로젝트별 API 호출 제한이 있습니다
- 초과 시 할당량 증가 요청 필요

## 🔍 문제 해결

### 1. 프로젝트 ID 오류
```
ValueError: GOOGLE_CLOUD_PROJECT 환경변수를 설정해주세요
```
**해결:** 환경변수 설정
```bash
export GOOGLE_CLOUD_PROJECT="your-project-id"
```

### 2. 인증 오류
```
google.auth.exceptions.DefaultCredentialsError
```
**해결:** gcloud 인증 실행
```bash
gcloud auth application-default login
```

### 3. Veo 모델 접근 불가
```
Permission denied or model not found
```
**해결:** 
- Veo 대기자 명단 신청 확인
- 올바른 리전 사용 확인
- API 활성화 확인

### 4. 할당량 초과
```
Quota exceeded
```
**해결:**
- [할당량 페이지](https://console.cloud.google.com/iam-admin/quotas)에서 증가 요청
- 또는 시간을 두고 재시도

## 📝 모델 이름 확인

Vertex AI에서 사용 가능한 모델:
- Gemini: `gemini-2.0-flash-exp`, `gemini-pro`, `gemini-pro-vision`
- Veo: `veo-001` (접근 권한 필요)
- Imagen: `imagen-3.0-generate-001`

최신 모델 목록은 [Vertex AI 문서](https://cloud.google.com/vertex-ai/generative-ai/docs/learn/models) 참조

## 🧪 테스트

실제 API 호출 전 프로젝트 설정 테스트:
```python
import vertexai

PROJECT_ID = "your-project-id"
LOCATION = "us-central1"

vertexai.init(project=PROJECT_ID, location=LOCATION)
print("✅ Vertex AI 연결 성공!")
```

## 📚 참고 자료

- [Vertex AI 문서](https://cloud.google.com/vertex-ai/docs)
- [Veo 문서](https://cloud.google.com/vertex-ai/generative-ai/docs/video/overview)
- [Gemini API 가이드](https://cloud.google.com/vertex-ai/generative-ai/docs/multimodal/overview)
- [Python SDK 레퍼런스](https://cloud.google.com/python/docs/reference/aiplatform/latest)
