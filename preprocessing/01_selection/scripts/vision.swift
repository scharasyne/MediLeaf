import Vision

// Read local render files only. Keep the independent transcript out of the corpus.
for path in CommandLine.arguments.dropFirst() {
    try autoreleasepool {
        let request = VNRecognizeTextRequest()
        request.usesLanguageCorrection = false
        request.recognitionLanguages = ["en-US", "es-ES"]
        try VNImageRequestHandler(url: URL(fileURLWithPath: path)).perform([request])
        let lines = (request.results ?? []).compactMap { $0.topCandidates(1).first?.string }
        try lines.joined(separator: "\n").write(
            toFile: path + ".txt", atomically: true, encoding: .utf8)
    }
}
