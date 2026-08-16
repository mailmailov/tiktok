import os
import requests
from flask import Flask, render_template, request, redirect, session

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "change-this-secret-key")

TIKTOK_CLIENT_KEY = os.getenv("TIKTOK_CLIENT_KEY")
TIKTOK_CLIENT_SECRET = os.getenv("TIKTOK_CLIENT_SECRET")
REDIRECT_URI = os.getenv("TIKTOK_REDIRECT_URI", "http://localhost:5000/callback")

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/login")
def login():
    auth_url = (
        "https://www.tiktok.com/v2/auth/authorize/"
        f"?client_key={TIKTOK_CLIENT_KEY}"
        "&response_type=code"
        "&scope=video.publish"
        f"&redirect_uri={REDIRECT_URI}"
        "&state=tiktok-login"
    )
    return redirect(auth_url)

@app.route("/callback")
def callback():
    code = request.args.get("code")
    if not code:
        return "TikTok authorization code tapılmadı.", 400

    data = {
        "client_key": TIKTOK_CLIENT_KEY,
        "client_secret": TIKTOK_CLIENT_SECRET,
        "code": code,
        "grant_type": "authorization_code",
        "redirect_uri": REDIRECT_URI
    }
    response = requests.post("https://open.tiktokapis.com/v2/oauth/token/", data=data)
    if response.status_code != 200:
        return f"TikTok OAuth xətası: {response.text}", 400

    token_data = response.json()
    session["access_token"] = token_data.get("access_token")
    session["open_id"] = token_data.get("open_id")
    return redirect("/")

@app.route("/upload", methods=["POST"])
def upload():
    access_token = session.get("access_token")
    if not access_token:
        return "Əvvəlcə TikTok hesabını qoş.", 401

    video = request.files.get("video")
    if not video:
        return "Video seçilməyib.", 400

    caption = request.form.get("caption", "")
    video_data = video.read()
    video_size = len(video_data)

    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json; charset=UTF-8"
    }
    body = {
        "post_info": {
            "title": caption,
            "privacy_level": "SELF_ONLY",
            "disable_duet": False,
            "disable_comment": False,
            "disable_stitch": False
        },
        "source_info": {
            "source": "FILE_UPLOAD",
            "video_size": video_size,
            "chunk_size": video_size,
            "total_chunk_count": 1
        }
    }
    response = requests.post(
        "https://open.tiktokapis.com/v2/post/publish/video/init/",
        headers=headers,
        json=body
    )
    if response.status_code != 200:
        return f"TikTok upload init xətası: {response.text}", 400

    result = response.json()
    upload_url = result["data"]["upload_url"]

    upload_headers = {
        "Content-Type": "video/mp4",
        "Content-Length": str(video_size),
        "Content-Range": f"bytes 0-{video_size - 1}/{video_size}"
    }
    upload_response = requests.put(upload_url, headers=upload_headers, data=video_data)
    if upload_response.status_code not in [200, 201, 204]:
        return f"Video göndərilmədi: {upload_response.text}", 400

    publish_id = result["data"].get("publish_id")
    return f"Video TikTok-a göndərildi! Publish ID: {publish_id}"

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", 5000)), debug=True)
