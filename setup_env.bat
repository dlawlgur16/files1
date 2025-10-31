@echo off
REM Windows 환경변수 설정 스크립트
REM 사용법: setup_env.bat your-project-id [location]

if "%1"=="" (
    echo 사용법: setup_env.bat YOUR_PROJECT_ID [LOCATION]
    echo 예시: setup_env.bat my-project-id us-central1
    echo.
    set /p PROJECT_ID="Google Cloud 프로젝트 ID를 입력하세요: "
) else (
    set PROJECT_ID=%1
)

if "%2"=="" (
    set LOCATION=us-central1
) else (
    set LOCATION=%2
)

echo.
echo 환경변수 설정 중...
setx GOOGLE_CLOUD_PROJECT "%PROJECT_ID%"
setx GOOGLE_CLOUD_LOCATION "%LOCATION%"

echo.
echo ✅ 환경변수 설정 완료!
echo    PROJECT_ID: %PROJECT_ID%
echo    LOCATION: %LOCATION%
echo.
echo ⚠️ 새 터미널 창을 열어야 환경변수가 적용됩니다.
echo    또는 현재 세션에서만 사용하려면:
echo    set GOOGLE_CLOUD_PROJECT=%PROJECT_ID%
echo    set GOOGLE_CLOUD_LOCATION=%LOCATION%
echo.
pause

