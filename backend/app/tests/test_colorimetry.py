import io
from unittest.mock import patch
import cv2
import numpy as np
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def create_dummy_image_bytes() -> bytes:
  """Genera una imagen sintética en memoria codificada como JPEG para las pruebas."""
  img = np.ones((200, 200, 3), dtype=np.uint8) * 210  # Imagen gris clara
  _, encoded = cv2.imencode(".jpg", img)
  return encoded.tobytes()


@patch("app.services.colorimetry.analyzer._detect_face_box")
def test_analyze_colorimetry_success(mock_detect):
  # 1. Simulamos que MediaPipe SÍ encontró un rostro (xmin, ymin, width, height en píxeles)
  mock_detect.return_value = (40, 40, 120, 120)

  # 2. Preparamos el archivo simulado
  img_bytes = create_dummy_image_bytes()

  # 3. Ejecutamos la petición POST al endpoint
  response = client.post(
      "/api/colorimetry?profile_id=user_abc123",
      files={"image": ("face.jpg", io.BytesIO(img_bytes), "image/jpeg")},
  )

  # 4. Verificamos las assertions
  assert response.status_code == 200
  data = response.json()
  assert data["profile_id"] == "user_abc123"
  assert data["status"] == "completed"
  assert "season" in data["result"]
  assert "undertone" in data["result"]
  assert "contrast" in data["result"]
  assert "metrics" in data["result"]


@patch("app.services.colorimetry.analyzer._detect_face_box")
def test_analyze_colorimetry_no_face(mock_detect):
  # Simulamos que MediaPipe NO detecta ningún rostro en la imagen
  mock_detect.return_value = None

  img_bytes = create_dummy_image_bytes()

  response = client.post(
      "/api/colorimetry?profile_id=user_abc123",
      files={"image": ("object.jpg", io.BytesIO(img_bytes), "image/jpeg")},
  )

  # Debe retornar un error 422 indicando que no se detectó un rostro
  assert response.status_code == 422
  assert "No se detectó un rostro claro" in response.json()["detail"]

def test_face_detector_runs_with_real_model():
  # Sin mocks: valida que el modelo .tflite carga con la versión instalada de MediaPipe.
  from app.services.colorimetry.analyzer import _detect_face_box

  gray = np.full((200, 200, 3), 210, dtype=np.uint8)
  assert _detect_face_box(gray) is None
