import 'package:google_mlkit_text_recognition/google_mlkit_text_recognition.dart';
import 'package:image_picker/image_picker.dart';

/// On-device offline OCR service using Google ML Kit (Android & iOS).
class MobileOcrService {
  final ImagePicker _picker = ImagePicker();

  Future<String?> pickAndRecognizeText({required ImageSource source}) async {
    final picked = await _picker.pickImage(source: source, imageQuality: 92);
    if (picked == null) return null;

    final inputImage = InputImage.fromFilePath(picked.path);
    final recognizer = TextRecognizer(script: TextRecognitionScript.latin);
    try {
      final recognized = await recognizer.processImage(inputImage);
      return recognized.text.trim();
    } finally {
      await recognizer.close();
    }
  }
}
