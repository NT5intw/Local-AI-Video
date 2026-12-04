import SwiftUI
import PhotosUI
import CoreML
import CoreImage
import Metal
import AVFoundation
import UniformTypeIdentifiers

@main struct LocalVideoApp: App {
    var body: some Scene { WindowGroup { ContentView() } }
}
struct ContentView: View {
    @State private var first: PhotosPickerItem?
    @State private var last: PhotosPickerItem?
    @State private var model: URL?
    @State private var importing = false
    @State private var busy = false
    @State private var status = "請選擇頭尾幀"
    @State private var output: URL?
    @State private var seconds = 3
    var body: some View {
        NavigationStack {
            Form {
                PhotosPicker(selection: $first, matching: .images) { Label(first == nil ? "選擇頭幀" : "頭幀已選擇", systemImage: "photo") }
                PhotosPicker(selection: $last, matching: .images) { Label(last == nil ? "選擇尾幀" : "尾幀已選擇", systemImage: "photo") }
                Button(model == nil ? "匯入相容 Core ML 模型" : "模型已選擇") { importing = true }.disabled(busy)
                Picker("秒數", selection: $seconds) { Text("3 秒").tag(3); Text("5 秒").tag(5) }
                Button("輸出本機測試影片") { start() }.disabled(busy || first == nil || last == nil)
                if busy { ProgressView() }
                Text(status)
                if let output { ShareLink(item: output) }
                Text(Bundle.main.url(forResource: "RIFE", withExtension: "mlmodelc") != nil ? "已內建 RIFE AI 補幀模型；本機運算。" : "未內建模型：匯入相容模型或進行非 AI 轉場測試。").font(.footnote)
            }.navigationTitle("Local AI Video")
        }
        .fileImporter(isPresented: $importing, allowedContentTypes: [UTType(filenameExtension: "mlpackage") ?? .package, UTType(filenameExtension: "mlmodel") ?? .data]) { result in
            do {
                let url = try result.get()
                let access = url.startAccessingSecurityScopedResource()
                defer { if access { url.stopAccessingSecurityScopedResource() } }
                let dest = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString).appendingPathExtension(url.pathExtension)
                try FileManager.default.copyItem(at: url, to: dest)
                model = dest
                status = "模型已匯入"
            } catch { status = error.localizedDescription }
        }
    }
    func start() {
        guard let first, let last else { return }
        busy = true; output = nil
        let duration = seconds, selectedModel = model ?? Bundle.main.url(forResource: "RIFE", withExtension: "mlmodelc")
        Task {
            do {
                guard let a = try await first.loadTransferable(type: Data.self), let b = try await last.loadTransferable(type: Data.self) else { throw Engine.failure("無法讀取圖片") }
                let start = Date()
                let url = try await Task.detached(priority: .userInitiated) { try await Engine.run(a, b, selectedModel, duration) }.value
                output = url
                status = "完成，耗時 \(Int(Date().timeIntervalSince(start))) 秒"
            } catch { status = error.localizedDescription }
            busy = false
        }
    }
}
enum Engine {
    static func failure(_ message: String) -> NSError { NSError(domain: "LocalVideo", code: 1, userInfo: [NSLocalizedDescriptionKey: message]) }
    static func run(_ a: Data, _ b: Data, _ url: URL?, _ seconds: Int) async throws -> URL {
        let config = MLModelConfiguration(); config.computeUnits = .all
        var model: MLModel?
        var time: MLMultiArrayConstraint?
        var w = 480, h = 640
        guard let original = CIImage(data: a, options: [.applyOrientationProperty: true]) else { throw failure("圖片無法解碼") }
        if original.extent.width > original.extent.height { w = 640; h = 480 }
        if let url {
            let compiled = url.pathExtension == "mlmodelc" ? url : try await MLModel.compileModel(at: url)
            let loaded = try MLModel(contentsOf: compiled, configuration: config)
            let inputs = loaded.modelDescription.inputDescriptionsByName
            guard let shape = inputs["img0"]?.imageConstraint, let second = inputs["img1"]?.imageConstraint, let t = inputs["timestep"]?.multiArrayConstraint, let out = loaded.modelDescription.outputDescriptionsByName["pred"]?.imageConstraint, shape.pixelsWide == second.pixelsWide, shape.pixelsHigh == second.pixelsHigh, shape.pixelsWide == out.pixelsWide, shape.pixelsHigh == out.pixelsHigh else { throw failure("模型格式不符：需要 img0、img1、timestep、pred，且尺寸一致") }
            w = shape.pixelsWide; h = shape.pixelsHigh
            model = loaded; time = t
        }
        guard w > 0, h > 0, w % 2 == 0, h % 2 == 0 else { throw failure("模型尺寸不支援") }
        guard let gpu = MTLCreateSystemDefaultDevice() else { throw failure("Metal 不可用") }
        let context = CIContext(mtlDevice: gpu)
        let bounds = CGRect(x: 0, y: 0, width: CGFloat(w), height: CGFloat(h))
        func render(_ image: CIImage) throws -> CVPixelBuffer {
            var pb: CVPixelBuffer?
            let attrs = [kCVPixelBufferIOSurfacePropertiesKey as String: [:]] as CFDictionary
            guard CVPixelBufferCreate(nil, w, h, kCVPixelFormatType_32BGRA, attrs, &pb) == kCVReturnSuccess, let pb else { throw failure("記憶體配置失敗") }
            context.render(image, to: pb, bounds: bounds, colorSpace: CGColorSpaceCreateDeviceRGB())
            return pb
        }
        func fit(_ data: Data) throws -> CIImage {
            guard let image = CIImage(data: data, options: [.applyOrientationProperty: true]), image.extent.width > 0, image.extent.height > 0 else { throw failure("無法解碼圖片") }
            let scale = max(CGFloat(w)/image.extent.width, CGFloat(h)/image.extent.height)
            let scaled = image.transformed(by: CGAffineTransform(scaleX: scale, y: scale))
            return scaled.transformed(by: CGAffineTransform(translationX: (CGFloat(w)-scaled.extent.width)/2-scaled.extent.minX, y: (CGFloat(h)-scaled.extent.height)/2-scaled.extent.minY)).cropped(to: bounds)
        }
        let leftImage = try fit(a), rightImage = try fit(b)
        let left = try render(leftImage), right = try render(rightImage)
        let out = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString).appendingPathExtension("mp4")
        let writer = try AVAssetWriter(outputURL: out, fileType: .mp4)
        let input = AVAssetWriterInput(mediaType: .video, outputSettings: [AVVideoCodecKey: AVVideoCodecType.h264, AVVideoWidthKey: w, AVVideoHeightKey: h])
        input.expectsMediaDataInRealTime = false
        let adaptor = AVAssetWriterInputPixelBufferAdaptor(assetWriterInput: input, sourcePixelBufferAttributes: [kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_32BGRA, kCVPixelBufferWidthKey as String: w, kCVPixelBufferHeightKey as String: h])
        guard writer.canAdd(input) else { throw failure("編碼器不支援尺寸") }
        writer.add(input)
        guard writer.startWriting() else { throw writer.error ?? failure("無法開始編碼") }
        writer.startSession(atSourceTime: .zero)
        let fps = 24, count = seconds * fps
        do {
            for i in 0..<count {
                if ProcessInfo.processInfo.thermalState == .critical { throw failure("手機過熱，已停止") }
                while !input.isReadyForMoreMediaData {
                    if writer.status != .writing { throw writer.error ?? failure("編碼中斷") }
                    try await Task.sleep(nanoseconds: 10_000_000)
                }
                try autoreleasepool {
                    let fraction = Double(i)/Double(count-1)
                    let frame: CVPixelBuffer
                    if i == 0 { frame = left }
                    else if i == count-1 { frame = right }
                    else if let model, let time {
                        let t = try MLMultiArray(shape: time.shape, dataType: time.dataType)
                        for k in 0..<t.count { t[k] = NSNumber(value: fraction) }
                        let features = try MLDictionaryFeatureProvider(dictionary: ["img0": MLFeatureValue(pixelBuffer: left), "img1": MLFeatureValue(pixelBuffer: right), "timestep": MLFeatureValue(multiArray: t)])
                        guard let pred = try model.prediction(from: features).featureValue(for: "pred")?.imageBufferValue else { throw failure("模型未輸出影格") }
                        frame = try render(CIImage(cvPixelBuffer: pred))
                    } else {
                        guard let filter = CIFilter(name: "CIDissolveTransition", parameters: [kCIInputImageKey: leftImage, kCIInputTargetImageKey: rightImage, kCIInputTimeKey: fraction]), let image = filter.outputImage else { throw failure("轉場失敗") }
                        frame = try render(image)
                    }
                    guard adaptor.append(frame, withPresentationTime: CMTime(value: Int64(i), timescale: Int32(fps))) else { throw writer.error ?? failure("寫入影格失敗") }
                }
            }
            input.markAsFinished()
            await writer.finishWriting()
            guard writer.status == .completed else { throw writer.error ?? failure("輸出失敗") }
            return out
        } catch { writer.cancelWriting(); try? FileManager.default.removeItem(at: out); throw error }
    }
}
