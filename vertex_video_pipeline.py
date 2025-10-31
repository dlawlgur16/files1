"""
Vertex AI를 사용한 Google Gemini -> Veo 3.1 비디오 생성 파이프라인
"""

import os
import time
from google import genai
from google.genai import types
from google.genai.errors import ClientError
from google.cloud import storage

# 환경변수 설정
os.environ["GOOGLE_GENAI_USE_VERTEXAI"] = "True"
PROJECT_ID = os.getenv("GOOGLE_CLOUD_PROJECT")
LOCATION = os.getenv("GOOGLE_CLOUD_LOCATION", "us-central1")


def initialize_client(project_id: str = None, location: str = None):
    """Google GenAI Client 초기화"""
    global PROJECT_ID, LOCATION
    
    # 프로젝트 ID 확인 및 설정
    if project_id:
        PROJECT_ID = project_id
    elif not PROJECT_ID:
        print("⚠️ GOOGLE_CLOUD_PROJECT 환경변수가 설정되지 않았습니다.")
        print("\n환경변수 설정 방법:")
        print("   Windows CMD: set GOOGLE_CLOUD_PROJECT=your-project-id")
        print("   Windows PowerShell: $env:GOOGLE_CLOUD_PROJECT='your-project-id'")
        print("\n또는 아래에 프로젝트 ID를 직접 입력해주세요:")
        PROJECT_ID = input("Google Cloud 프로젝트 ID를 입력하세요: ").strip()
        if not PROJECT_ID:
            raise ValueError("프로젝트 ID가 필요합니다. 환경변수 설정 또는 직접 입력해주세요.")
    
    # 리전 설정
    if location:
        LOCATION = location
    elif not LOCATION:
        LOCATION = input("리전을 입력하세요 (기본: us-central1): ").strip() or "us-central1"
    
    # Vertex AI 사용을 위한 환경변수 설정
    os.environ["GOOGLE_CLOUD_PROJECT"] = PROJECT_ID
    os.environ["GOOGLE_CLOUD_LOCATION"] = LOCATION
    
    client = genai.Client()
    print(f"✅ Vertex AI 초기화 완료 (Project: {PROJECT_ID}, Location: {LOCATION})\n")
    return client


def upload_local_image_to_gcs(local_folder: str, bucket_name: str, prefix: str = "refs/") -> tuple[str, str]:
    """로컬 폴더에서 첫 번째 이미지 파일을 찾아 GCS에 업로드하고 gs:// URI와 mime 반환"""
    exts = [".png", ".jpg", ".jpeg", ".webp"]
    # 경로 정규화
    local_folder = os.path.abspath(os.path.expanduser(local_folder))
    if not os.path.isdir(local_folder):
        raise ValueError("로컬 이미지 폴더 경로가 올바르지 않습니다")

    # 첫 번째 이미지 선택
    candidates = [f for f in os.listdir(local_folder) if os.path.splitext(f)[1].lower() in exts]
    if not candidates:
        raise ValueError("폴더에 이미지(.png/.jpg/.jpeg/.webp)가 없습니다")

    first = candidates[0]
    local_path = os.path.join(local_folder, first)
    ext = os.path.splitext(first)[1].lower()
    mime = "image/png" if ext == ".png" else ("image/jpeg" if ext in [".jpg", ".jpeg"] else "image/webp")

    client = storage.Client(project=PROJECT_ID)
    bucket = client.bucket(bucket_name)
    if not bucket.exists():
        bucket.location = LOCATION
        client.create_bucket(bucket)

    blob_path = prefix + first
    blob = bucket.blob(blob_path)
    blob.upload_from_filename(local_path, content_type=mime)

    gs_uri = f"gs://{bucket_name}/{blob_path}"
    return gs_uri, mime


def generate_video_prompt(client, user_input: str, reference_images: list[str] | None = None) -> str:
    """
    1단계: Gemini를 사용하여 비디오 생성용 (8초) 프롬프트 제작
    """
    print("📝 1단계: Gemini로 8초 비디오 프롬프트 생성 중...")

    reference_section = ""
    if reference_images:
        joined = "\n".join(f"- {u}" for u in reference_images if u.strip())
        if joined:
            reference_section = f"\n참조 이미지(가능하면 유사한 구도/질감 반영):\n{joined}\n"

    prompt = f"""You are an expert cinematic video director creating short ads with Veo 3.1. 
Write a detailed English prompt that describes a **luxury cinematic advertisement** for the following idea.

Product background:
{user_input}

Focus only on the first 8 seconds of the ad (intro sequence). 
The goal is to make it visually captivating, smooth, and high-quality for Instagram Reels or TikTok.

Include:
- Clear **scene direction** (where we are, what’s shown, what happens)
- **Camera movement** (ex: slow tracking, dolly in, macro close-up)
- **Lighting & color tone** (ex: golden hour glow, warm cinematic)
- **Texture and materials** (ex: glass reflection, golden liquid)
- **Atmosphere & feeling** (ex: elegant, natural, Moroccan luxury)
- Style: 720p, horizontal 16:9, cinematic color grade, smooth transitions
- Duration: around 8 seconds

Only output the final English prompt — no explanation."""
    
    response = client.models.generate_content(
        model="gemini-2.0-flash-exp",
        contents=prompt
    )
    
    video_prompt = response.text.strip()
    
    print(f"✅ 생성된 8초 프롬프트:\n{video_prompt}\n")
    return video_prompt


def generate_extend_prompt(client, user_input: str) -> str:
    """
    2단계: Veo 3.1 확장용 7초 프롬프트 생성
    """
    print("📝 2단계: Gemini로 확장(7초) 프롬프트 생성 중...")

    extend_prompt = f"""
You are continuing the same Veo 3.1 cinematic advertisement for the product below. 
Write a detailed English prompt for the **next 7 seconds** (extension part).

Product background:
{user_input}

Continue smoothly from the previous desert and bottle intro scene. 
Show usage and emotional resonance.

Include:
- Human interaction (hands applying oil, glowing skin, hair shine)
- Smooth camera transition from previous shot
- Warm, elegant lighting and premium beauty tone
- Final hero shot of product on stone pedestal with golden backlight
- Text overlay: "One drop of golden miracle – 100% Organic Argan Oil, Made in Morocco"
- 720p, horizontal 16:9, cinematic soft motion, duration around 7 seconds

Output only the final English prompt text.
"""

    response = client.models.generate_content(
        model="gemini-2.0-flash-exp",
        contents=extend_prompt
    )
    
    extend_video_prompt = response.text.strip()
    
    print(f"✅ 생성된 확장(7초) 프롬프트:\n{extend_video_prompt}\n")
    return extend_video_prompt


def generate_video(client, prompt: str, output_gcs_uri: str = None, image_gcs_uri: str | None = None, aspect_ratio: str = "16:9", image_mime: str | None = None) -> tuple:
    """
    3단계: Veo 3.1로 비디오 생성 (720p, 16:9)
    """
    print("🎬 3단계: Veo 3.1로 비디오 생성 중...")
    print("   (비디오 생성에는 몇 분이 걸릴 수 있습니다...)")
    print("   설정: 720p, 16:9")
    
    config = types.GenerateVideosConfig(
        aspect_ratio="16:9",
        resolution="720p"
    )
    if output_gcs_uri:
        config.output_gcs_uri = output_gcs_uri
    
    image_obj = None
    if image_gcs_uri:
        image_obj = types.Image(gcs_uri=image_gcs_uri, mime_type=(image_mime or "image/png"))
    
    # 재시도 로직 추가 (최대 3회)
    max_retries = 3
    retry_delay = 30  # 초
    operation = None
    
    for attempt in range(max_retries):
        try:
            print(f"   📡 시도 {attempt + 1}/{max_retries}...")
            
            operation = client.models.generate_videos(
                model="veo-3.1-generate-preview",
                prompt=prompt,
                image=image_obj if image_obj else None,
                config=config
            )
            
            print("   ⏳ 비디오 생성 중... (Operation ID:", operation.name.split('/')[-1], ")")
            
            # 완료까지 폴링
            start = time.time()
            while not operation.done:
                if time.time() - start > 600:
                    raise TimeoutError("비디오 생성 대기 시간 초과(10분)")
                time.sleep(15)
                operation = client.operations.get(operation)
                print("   ...진행중")
            
            # 에러 확인
            if hasattr(operation, 'error') and operation.error:
                error = operation.error
                error_code = error.get('code') if isinstance(error, dict) else getattr(error, 'code', None)
                error_message = error.get('message') if isinstance(error, dict) else getattr(error, 'message', str(error))
                
                print(f"   ⚠️ 오류 발생 (코드 {error_code}): {error_message}")
                
                # Internal error (code 13) 또는 일시적 오류인 경우 재시도
                if error_code in [13, 8, 14] and attempt < max_retries - 1:
                    print(f"   🔄 {retry_delay}초 후 재시도합니다...")
                    time.sleep(retry_delay)
                    continue
                else:
                    raise Exception(f"비디오 생성 실패: {error}")
            
            # 성공적으로 완료된 경우 루프 탈출
            break
            
        except TimeoutError as te:
            if attempt < max_retries - 1:
                print(f"   ⚠️ 타임아웃 발생. {retry_delay}초 후 재시도합니다...")
                time.sleep(retry_delay)
                continue
            else:
                raise te
        except Exception as e:
            error_str = str(e)
            # 재시도 가능한 오류인지 확인
            if ("Internal error" in error_str or "code': 13" in error_str or "temporarily unavailable" in error_str) and attempt < max_retries - 1:
                print(f"   ⚠️ 오류 발생: {e}")
                print(f"   🔄 {retry_delay}초 후 재시도합니다...")
                time.sleep(retry_delay)
                continue
            else:
                raise e
    
    if operation is None:
        raise Exception("비디오 생성 실패: operation이 생성되지 않았습니다")
    
    # operation 완료 후 상태 확인
    print("\n   🔍 operation 완료 후 상태 확인:")
    print(f"   - operation.done: {operation.done}")
    print(f"   - operation type: {type(operation)}")
    
    # operation의 모든 속성 확인
    operation_attrs = [attr for attr in dir(operation) if not attr.startswith('_')]
    print(f"   - operation 주요 속성: {operation_attrs[:20]}")
    
    # 최종 에러 확인 (재시도 후에도 실패한 경우)
    if hasattr(operation, 'error') and operation.error:
        error = operation.error
        error_code = error.get('code') if isinstance(error, dict) else getattr(error, 'code', None)
        error_message = error.get('message') if isinstance(error, dict) else getattr(error, 'message', str(error))
        print(f"   ❌ Operation error: {error}")
        raise Exception(f"비디오 생성 실패: {error}")
    
    # 다양한 방법으로 result 가져오기
    result = None
    
    # 방법 1: metadata에서 확인
    if hasattr(operation, 'metadata') and operation.metadata:
        print("   ✓ metadata 발견")
        metadata = operation.metadata
        if hasattr(metadata, 'video_uri') and metadata.video_uri:
            print(f"   ✓ metadata.video_uri 발견: {metadata.video_uri}")
            return metadata.video_uri, None
    
    # 방법 2: response 속성
    if hasattr(operation, 'response'):
        result = operation.response
        print(f"   ✓ response 속성 발견: {type(result)}")
    
    # 방법 3: result 속성
    if not result and hasattr(operation, 'result'):
        result_attr = getattr(operation, 'result')
        if callable(result_attr):
            try:
                result = result_attr()
                print(f"   ✓ result() 메서드 호출 성공: {type(result)}")
            except Exception as e:
                print(f"   ✗ result() 호출 실패: {e}")
        else:
            result = result_attr
            print(f"   ✓ result 속성 발견: {type(result)}")
    
    # 방법 4: output_gcs_uri가 config에 지정된 경우 해당 경로 확인
    if not result and output_gcs_uri:
        print(f"   ℹ️ output_gcs_uri 확인 중: {output_gcs_uri}")
        try:
            from google.cloud import storage
            storage_client = storage.Client(project=PROJECT_ID)
            parts = output_gcs_uri.replace("gs://", "").split("/", 1)
            bucket_name = parts[0]
            blob_path = parts[1] if len(parts) > 1 else ""
            
            bucket = storage_client.bucket(bucket_name)
            blob = bucket.blob(blob_path)
            
            # 파일이 생성될 때까지 대기 (최대 60초)
            wait_start = time.time()
            while time.time() - wait_start < 60:
                if blob.exists():
                    print(f"   ✅ GCS 파일 확인됨: {output_gcs_uri}")
                    return output_gcs_uri, None
                time.sleep(5)
            
            print(f"   ⚠️ GCS 파일이 생성되지 않음")
        except Exception as e:
            print(f"   ⚠️ GCS 확인 중 오류: {e}")
    
    # result가 None이면 operation 객체 자체 분석
    if result is None:
        print("   ⚠️ result가 None입니다. operation 객체 직접 분석...")
        
        # operation의 모든 callable이 아닌 속성 출력
        for attr in operation_attrs[:30]:
            try:
                val = getattr(operation, attr)
                if not callable(val):
                    val_str = str(val)[:100]
                    print(f"   - {attr}: {val_str}")
            except Exception as e:
                print(f"   - {attr}: <접근 불가: {e}>")
        
        raise Exception("비디오 생성 실패: result를 가져올 수 없습니다")
    
    # result에서 비디오 URI 추출
    video_uri = None
    video_object = None
    local_file_path = None
    
    try:
        # 1) generated_samples
        if hasattr(result, 'generated_samples') and result.generated_samples:
            for sample in result.generated_samples:
                if hasattr(sample, 'video') and hasattr(sample.video, 'uri'):
                    video_uri = sample.video.uri
                    video_object = sample.video
                    break
                elif hasattr(sample, 'video') and hasattr(sample.video, 'video_bytes'):
                    ts = int(time.time())
                    local_file_path = os.path.abspath(f"video_{ts}.mp4")
                    with open(local_file_path, 'wb') as f:
                        f.write(sample.video.video_bytes)
                    video_uri = local_file_path
                    video_object = sample.video
                    break
        
        # 2) generated_videos
        if not video_uri and hasattr(result, 'generated_videos') and result.generated_videos:
            first = result.generated_videos[0]
            if hasattr(first, 'video'):
                if hasattr(first.video, 'uri') and first.video.uri:
                    video_uri = first.video.uri
                    video_object = first.video
                elif hasattr(first.video, 'video_bytes') and first.video.video_bytes:
                    ts = int(time.time())
                    local_file_path = os.path.abspath(f"video_{ts}.mp4")
                    with open(local_file_path, 'wb') as f:
                        f.write(first.video.video_bytes)
                    video_uri = local_file_path
                    video_object = first.video
        
        # 3) video.uri
        if not video_uri and hasattr(result, 'video'):
            if hasattr(result.video, 'uri') and result.video.uri:
                video_uri = result.video.uri
                video_object = result.video
            elif hasattr(result.video, 'video_bytes') and result.video.video_bytes:
                ts = int(time.time())
                local_file_path = os.path.abspath(f"video_{ts}.mp4")
                with open(local_file_path, 'wb') as f:
                    f.write(result.video.video_bytes)
                video_uri = local_file_path
                video_object = result.video
        
        # 4) videos 배열
        if not video_uri and hasattr(result, 'videos') and result.videos:
            first = result.videos[0]
            if hasattr(first, 'uri') and first.uri:
                video_uri = first.uri
                video_object = first
            elif hasattr(first, 'gcs_uri') and first.gcs_uri:
                video_uri = first.gcs_uri
                video_object = first
        
        # 5) output_gcs_uri 직접
        if not video_uri and hasattr(result, 'output_gcs_uri') and result.output_gcs_uri:
            video_uri = result.output_gcs_uri
    
    except Exception as e:
        print(f"   ⚠️ URI 추출 중 오류: {e}")
        import traceback
        traceback.print_exc()
    
    if video_uri:
        label = "파일" if local_file_path else "URI"
        print(f"✅ 비디오 생성 완료!\n   {label}: {video_uri}\n")
        return video_uri, video_object
    else:
        print("\n   ❌ 모든 방법으로 URI를 찾을 수 없습니다")
        print("   result 객체 상세:")
        try:
            for attr in dir(result):
                if not attr.startswith('_'):
                    try:
                        val = getattr(result, attr)
                        if not callable(val):
                            print(f"     - {attr}: {str(val)[:100]}")
                    except:
                        pass
        except:
            pass
        raise Exception("비디오 생성 실패: URI를 찾을 수 없습니다")

def extend_video(client, video_object, prompt: str, output_gcs_uri: str = None) -> tuple:
    """
    4단계: Veo 2.0으로 비디오 확장 (720p, 16:9)
    """
    print("⏩ 4단계: Veo 2.0으로 비디오 확장 중...")
    print("   (비디오 확장에는 몇 분이 걸릴 수 있습니다...)")
    print("   설정: Veo 2.0, 720p, 16:9")
    
    # video_object가 로컬 파일 경로인 경우 GCS에 업로드 필요
    if isinstance(video_object, str) and not video_object.startswith("gs://"):
        print(f"   ℹ️ 로컬 비디오 파일을 GCS에 업로드 중: {video_object}")
        try:
            from google.cloud import storage
            storage_client = storage.Client(project=PROJECT_ID)
            
            # 버킷 이름 추출 또는 생성
            bucket_name = f"{PROJECT_ID}-videos"
            bucket = storage_client.bucket(bucket_name)
            if not bucket.exists():
                bucket.location = LOCATION
                storage_client.create_bucket(bucket)
                print(f"   ✅ 버킷 생성: {bucket_name}")
            
            # 로컬 파일을 GCS에 업로드
            timestamp = int(time.time())
            blob_path = f"source_videos/video_{timestamp}.mp4"
            blob = bucket.blob(blob_path)
            blob.upload_from_filename(video_object, content_type="video/mp4")
            
            video_gcs_uri = f"gs://{bucket_name}/{blob_path}"
            print(f"   ✅ GCS 업로드 완료: {video_gcs_uri}")
            
            # video_object를 GCS URI 기반 객체로 재생성
            video_object = types.Video(gcs_uri=video_gcs_uri, mime_type="video/mp4")
        except Exception as upload_error:
            print(f"   ⚠️ GCS 업로드 실패: {upload_error}")
            raise Exception(f"비디오 확장 실패: 로컬 파일을 GCS에 업로드할 수 없습니다")
    
    # video_object가 None이거나 uri가 없는 경우 처리
    if video_object is None:
        raise Exception("비디오 확장 실패: video_object가 None입니다")
    
    # video_object에 uri 속성이 있는지 확인
    if hasattr(video_object, 'uri') and video_object.uri:
        print(f"   ℹ️ 비디오 URI: {video_object.uri}")
    elif hasattr(video_object, 'gcs_uri') and video_object.gcs_uri:
        print(f"   ℹ️ 비디오 GCS URI: {video_object.gcs_uri}")
    else:
        print(f"   ⚠️ video_object 타입: {type(video_object)}")
        print(f"   ⚠️ video_object 속성: {[attr for attr in dir(video_object) if not attr.startswith('_')][:10]}")
    
    config = types.GenerateVideosConfig(
        aspect_ratio="16:9",
        resolution="720p"
    )
    if output_gcs_uri:
        config.output_gcs_uri = output_gcs_uri
    
    # 재시도 로직 추가 (최대 3회)
    max_retries = 3
    retry_delay = 30  # 초
    
    for attempt in range(max_retries):
        try:
            print(f"   📡 시도 {attempt + 1}/{max_retries}...")
            
            # Veo 2.0의 확장 기능 사용
            operation = client.models.generate_videos(
                model="veo-2.0-generate-preview",
                prompt=prompt,
                video=video_object,
                config=config
            )
            
            print("   ⏳ 비디오 확장 중... (Operation ID:", operation.name.split('/')[-1], ")")
            start = time.time()
            
            while not operation.done:
                if time.time() - start > 600:
                    raise TimeoutError("비디오 확장 대기 시간 초과(10분)")
                time.sleep(15)
                operation = client.operations.get(operation)
                print("   ...진행중")
            
            # 에러 확인
            if hasattr(operation, 'error') and operation.error:
                error = operation.error
                error_code = error.get('code') if isinstance(error, dict) else getattr(error, 'code', None)
                error_message = error.get('message') if isinstance(error, dict) else getattr(error, 'message', str(error))
                
                print(f"   ⚠️ 오류 발생 (코드 {error_code}): {error_message}")
                
                # Internal error (code 13)인 경우 재시도
                if error_code == 13 and attempt < max_retries - 1:
                    print(f"   🔄 {retry_delay}초 후 재시도합니다...")
                    time.sleep(retry_delay)
                    continue
                else:
                    raise Exception(f"비디오 확장 실패: {error}")
            
            # 성공적으로 완료된 경우
            break
            
        except TimeoutError as te:
            if attempt < max_retries - 1:
                print(f"   ⚠️ 타임아웃 발생. {retry_delay}초 후 재시도합니다...")
                time.sleep(retry_delay)
                continue
            else:
                raise te
        except Exception as e:
            if attempt < max_retries - 1:
                print(f"   ⚠️ 오류 발생: {e}")
                print(f"   🔄 {retry_delay}초 후 재시도합니다...")
                time.sleep(retry_delay)
                continue
            else:
                raise e
    
    # operation 완료 후 응답 처리
    print("\n   🔍 operation 완료 후 상태 확인:")
    print(f"   - operation.done: {operation.done}")
    
    result = None
    
    # response 속성에서 결과 가져오기
    if hasattr(operation, 'response'):
        result = operation.response
        print(f"   ✓ response 속성 발견: {type(result)}")
    
    # result 속성 확인
    if not result and hasattr(operation, 'result'):
        result_attr = getattr(operation, 'result')
        if callable(result_attr):
            try:
                result = result_attr()
                print(f"   ✓ result() 메서드 호출 성공: {type(result)}")
            except Exception as e:
                print(f"   ✗ result() 호출 실패: {e}")
        else:
            result = result_attr
            print(f"   ✓ result 속성 발견: {type(result)}")
    
    # metadata 확인
    if not result and hasattr(operation, 'metadata') and operation.metadata:
        print("   ✓ metadata 발견")
        metadata = operation.metadata
        if hasattr(metadata, 'video_uri'):
            print(f"   ✓ metadata.video_uri 발견: {metadata.video_uri}")
            return metadata.video_uri, None
    
    # output_gcs_uri가 지정된 경우 해당 경로 확인
    if not result and output_gcs_uri:
        print(f"   ℹ️ output_gcs_uri 확인 중: {output_gcs_uri}")
        try:
            from google.cloud import storage
            storage_client = storage.Client(project=PROJECT_ID)
            parts = output_gcs_uri.replace("gs://", "").split("/", 1)
            bucket_name = parts[0]
            blob_path = parts[1] if len(parts) > 1 else ""
            
            bucket = storage_client.bucket(bucket_name)
            blob = bucket.blob(blob_path)
            
            # 파일이 생성될 때까지 대기 (최대 60초)
            wait_start = time.time()
            while time.time() - wait_start < 60:
                if blob.exists():
                    print(f"   ✅ GCS 파일 확인됨: {output_gcs_uri}")
                    return output_gcs_uri, None
                time.sleep(5)
            
            print(f"   ⚠️ GCS 파일이 생성되지 않음")
        except Exception as e:
            print(f"   ⚠️ GCS 확인 중 오류: {e}")
    
    if result is None:
        print("   ⚠️ result가 None입니다")
        raise Exception("비디오 확장 실패: result를 가져올 수 없습니다")
    
    # result에서 비디오 URI 추출
    extended_uri = None
    extended_video_object = None
    local_file_path = None
    
    try:
        # generated_samples
        if hasattr(result, 'generated_samples') and result.generated_samples:
            for sample in result.generated_samples:
                if hasattr(sample, 'video'):
                    if hasattr(sample.video, 'uri') and sample.video.uri:
                        extended_uri = sample.video.uri
                        extended_video_object = sample.video
                        break
                    elif hasattr(sample.video, 'video_bytes') and sample.video.video_bytes:
                        ts = int(time.time())
                        local_file_path = os.path.abspath(f"extended_video_{ts}.mp4")
                        with open(local_file_path, 'wb') as f:
                            f.write(sample.video.video_bytes)
                        extended_uri = local_file_path
                        extended_video_object = sample.video
        
        # generated_videos
        if not extended_uri and hasattr(result, 'generated_videos') and result.generated_videos:
            first = result.generated_videos[0]
            if hasattr(first, 'video'):
                if hasattr(first.video, 'uri') and first.video.uri:
                    extended_uri = first.video.uri
                    extended_video_object = first.video
                elif hasattr(first.video, 'video_bytes') and first.video.video_bytes:
                    ts = int(time.time())
                    local_file_path = os.path.abspath(f"extended_video_{ts}.mp4")
                    with open(local_file_path, 'wb') as f:
                        f.write(first.video.video_bytes)
                    extended_uri = local_file_path
                    extended_video_object = first.video
        
        # video.uri
        if not extended_uri and hasattr(result, 'video'):
            if hasattr(result.video, 'uri') and result.video.uri:
                extended_uri = result.video.uri
                extended_video_object = result.video
            elif hasattr(result.video, 'video_bytes') and result.video.video_bytes:
                ts = int(time.time())
                local_file_path = os.path.abspath(f"extended_video_{ts}.mp4")
                with open(local_file_path, 'wb') as f:
                    f.write(result.video.video_bytes)
                extended_uri = local_file_path
                extended_video_object = result.video
    
    except Exception as e:
        print(f"   ⚠️ URI 추출 중 오류: {e}")
        import traceback
        traceback.print_exc()
    
    if extended_uri:
        label = "파일" if local_file_path else "URI"
        print(f"✅ 비디오 확장 완료!\n   {label}: {extended_uri}\n")
        return extended_uri, extended_video_object
    else:
        print("\n   ❌ 모든 방법으로 URI를 찾을 수 없습니다")
        raise Exception("비디오 확장 실패: URI를 찾을 수 없습니다")

def main():
    """
    전체 파이프라인 실행
    """
    print("=" * 70)
    print("🎥 Vertex AI: Gemini → Veo 3.1 비디오 생성 파이프라인")
    print("=" * 70 + "\n")
    
    try:
        # 환경변수에서 가져오거나 사용자 입력 받기
        client = initialize_client()
        
        user_input = input("만들고 싶은 영상 아이디어를 입력하세요: ")
        print()
        
        use_gcs = input("Cloud Storage에 저장하시겠습니까? (y/n): ").lower() == 'y'
        output_gcs_uri = None
        if use_gcs:
            temp_uri = input("GCS URI 입력 (예: gs://my-bucket/videos/): ").strip()
            output_gcs_uri = temp_uri if temp_uri.startswith("gs://") else None
            print()
        
        ref_input = input("참조 이미지 URL 입력 (여러 개는 쉼표로, 없으면 Enter): ")
        reference_images = [s.strip() for s in ref_input.split(',')] if ref_input.strip() else None
        
        # 종횡비는 16:9로 고정 (Veo 확장 기능 요구사항)
        aspect_ratio = "16:9"
        print("   ℹ️ 종횡비: 16:9 (고정)")
        # 로컬 폴더에서 이미지 업로드 또는 직접 GCS URI 사용
        image_gcs_uri = None
        image_mime = None
        # 1) 사용자 입력, 2) 기본 폴더 자동 감지, 3) 직접 GCS
        local_folder = input("로컬 이미지 폴더 경로 입력(없으면 자동 감지/Enter): ").strip()
        if not local_folder:
            # 기본 폴더 자동 감지
            default_folder = os.path.join(
                os.path.expanduser("~"),
                "Desktop",
                "VisualLux-AI---AI-Powered-Advertising-Video-Generator",
                "code",
                "photos",
            )
            if os.path.isdir(default_folder):
                local_folder = default_folder
        if local_folder:
            # 버킷 자동 결정: 입력 없으면 <PROJECT_ID>-videos 사용
            bucket_for_images = input("이미지 업로드 버킷(없으면 자동: <PROJECT_ID>-videos): ").strip()
            if not bucket_for_images:
                bucket_for_images = f"{PROJECT_ID}-videos"
            try:
                uploaded_uri, mime = upload_local_image_to_gcs(local_folder, bucket_for_images, prefix="refs/")
                image_gcs_uri, image_mime = uploaded_uri, mime
                print(f"✅ 이미지 업로드 완료: {uploaded_uri} ({mime})")
            except Exception as e:
                print(f"⚠️ 로컬 폴더 이미지 업로드 실패: {e}. GCS 직접 URI 입력으로 대체합니다.")
        if not image_gcs_uri:
            maybe_gcs = input("직접 GCS 이미지 URI 입력(없으면 Enter): ").strip()
            if maybe_gcs.startswith("gs://"):
                image_gcs_uri = maybe_gcs
        
        # 1단계: 8초 프롬프트 생성
        video_prompt = generate_video_prompt(client, user_input, reference_images)
        
        # 2단계: 비디오 생성
        video_uri, video_object = generate_video(client, video_prompt, output_gcs_uri, image_gcs_uri, aspect_ratio, image_mime)
        
        # 3단계: Veo 2.0으로 비디오 확장
        print("\n비디오를 Veo 2.0으로 확장하시겠습니까?")
        extend_input = input("연장하려면 'y', 건너뛰려면 'n': ").strip().lower()
        extend_choice = extend_input == 'y'
        extended_video_uri = None
        extended_video_object = None
        
        if extend_choice:
            print(f"\n확장을 시작합니다... (입력: '{extend_input}')")
            try:
                # Veo 2.0 확장은 큰 파일이므로 GCS URI가 필수입니다
                extend_output_gcs_uri = output_gcs_uri
                if not extend_output_gcs_uri:
                    print("   ⚠️ Veo 2.0 확장은 큰 파일이므로 Cloud Storage에 저장해야 합니다.")
                    bucket_name = f"{PROJECT_ID}-videos"
                    timestamp = int(time.time())
                    extend_output_gcs_uri = f"gs://{bucket_name}/extended/extended_video_{timestamp}.mp4"
                    print(f"   📦 자동 GCS URI 생성: {extend_output_gcs_uri}")
                    
                    # 버킷이 없으면 생성
                    try:
                        storage_client = storage.Client(project=PROJECT_ID)
                        bucket = storage_client.bucket(bucket_name)
                        if not bucket.exists():
                            bucket.location = LOCATION
                            storage_client.create_bucket(bucket)
                            print(f"   ✅ 버킷 생성 완료: {bucket_name}")
                    except Exception as bucket_error:
                        print(f"   ⚠️ 버킷 확인/생성 중 오류 (계속 진행): {bucket_error}")
                
                extend_prompt_text = generate_extend_prompt(client, user_input)
                
                # Veo 2.0의 확장 기능 사용 (ffmpeg 불필요)
                # video_object를 직접 전달하여 첫 번째 비디오에 자연스럽게 확장
                print("   🔄 extend_video 함수 호출 중...")
                extended_video_uri, extended_video_object = extend_video(
                    client,
                    video_object,
                    extend_prompt_text,
                    extend_output_gcs_uri
                )
                print("   ✅ extend_video 함수 완료")
            except Exception as e:
                print(f"\n   ⚠️ 비디오 확장 중 오류 발생: {str(e)}")
                import traceback
                traceback.print_exc()
                print("\n   ⚠️ 확장을 건너뛰고 첫 번째 비디오만 반환합니다.")
                extended_video_uri = None
        else:
            print(f"확장을 건너뜁니다. (입력: '{extend_input}')")
        
        print("=" * 70)
        print("🎉 완료!")
        print("=" * 70)
        print(f"첫 번째 비디오: {video_uri}")
        if extended_video_uri:
            print(f"확장된 비디오 (Veo 2.0으로 확장): {extended_video_uri}")
            print("   ℹ️ Veo 2.0의 확장 기능으로 자연스럽게 연장되었습니다 (720p, 16:9)")
        
        if not output_gcs_uri:
            print("\n💡 비디오를 다운로드하려면 위 URI를 사용하세요.")
        else:
            print(f"\n💡 비디오가 {output_gcs_uri}에 저장되었습니다.")
        
    except Exception as e:
        print(f"\n❌ 오류 발생: {str(e)}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
