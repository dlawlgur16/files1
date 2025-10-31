"""
Vertex AI 연결 테스트 스크립트 (Veo 3.1용)
"""

import os
import sys

def test_vertex_ai_connection():
    """Vertex AI 설정 및 연결 테스트"""
    
    print("🔍 Vertex AI 설정 확인 중...\n")
    
    # 1. 환경변수 확인
    project_id = os.getenv("GOOGLE_CLOUD_PROJECT")
    location = os.getenv("GOOGLE_CLOUD_LOCATION", "us-central1")
    
    print("1️⃣ 환경변수 확인:")
    if project_id:
        print(f"   ✅ GOOGLE_CLOUD_PROJECT: {project_id}")
    else:
        print(f"   ❌ GOOGLE_CLOUD_PROJECT: 설정되지 않음")
        print("      해결: export GOOGLE_CLOUD_PROJECT='your-project-id'")
        return False
    
    print(f"   ✅ GOOGLE_CLOUD_LOCATION: {location}\n")
    
    # 2. 패키지 확인
    print("2️⃣ 필수 패키지 확인:")
    try:
        from google import genai
        print(f"   ✅ google-genai 설치됨")
    except ImportError:
        print("   ❌ google-genai 설치 필요")
        print("      해결: pip install google-genai --break-system-packages")
        return False
    
    try:
        import google.auth
        print(f"   ✅ google-auth 설치됨\n")
    except ImportError:
        print("   ❌ google-auth 설치 필요")
        return False
    
    # 3. 인증 확인
    print("3️⃣ Google Cloud 인증 확인:")
    try:
        from google.auth import default
        credentials, project = default()
        print(f"   ✅ 인증 성공")
        print(f"   프로젝트: {project}\n")
    except Exception as e:
        print(f"   ❌ 인증 실패: {e}")
        print("      해결: gcloud auth application-default login")
        return False
    
    # 4. GenAI Client 초기화 테스트
    print("4️⃣ GenAI Client 초기화:")
    try:
        os.environ["GOOGLE_GENAI_USE_VERTEXAI"] = "True"
        os.environ["GOOGLE_CLOUD_PROJECT"] = project_id
        os.environ["GOOGLE_CLOUD_LOCATION"] = location
        
        from google import genai
        client = genai.Client()
        print(f"   ✅ Client 초기화 성공!\n")
    except Exception as e:
        print(f"   ❌ 초기화 실패: {e}\n")
        return False
    
    # 5. Gemini 모델 테스트
    print("5️⃣ Gemini 모델 테스트:")
    try:
        response = client.models.generate_content(
            model="gemini-2.0-flash-exp",
            contents="Say 'Hello from Vertex AI!' in Korean"
        )
        
        print(f"   ✅ Gemini 응답: {response.text[:100]}...\n")
    except Exception as e:
        print(f"   ⚠️ Gemini 테스트 실패: {e}")
        print(f"      (모델 접근 권한을 확인하세요)\n")
    
    print("=" * 60)
    print("🎉 Vertex AI 기본 설정이 완료되었습니다!")
    print("=" * 60)
    print("\n다음 단계:")
    print("1. Veo 3.1 모델 접근 권한 확인")
    print("2. vertex_video_pipeline.py 실행")
    print("\n⚠️ 참고:")
    print("- Veo 3.1은 프리뷰 모델입니다")
    print("- 사용 가능한 모델: veo-3.1-generate-preview")
    print("- 또는 빠른 버전: veo-3.1-fast-generate-preview")
    
    return True


if __name__ == "__main__":
    success = test_vertex_ai_connection()
    sys.exit(0 if success else 1)
