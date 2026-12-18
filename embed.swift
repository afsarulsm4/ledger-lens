import Foundation
import NaturalLanguage
guard let model = NLEmbedding.sentenceEmbedding(for: .english) else { exit(2) }
let input = try JSONDecoder().decode([String].self, from:FileHandle.standardInput.readDataToEndOfFile())
let vectors = input.map { model.vector(for:String($0.prefix(1000))) ?? [] }
FileHandle.standardOutput.write(try JSONEncoder().encode(vectors))
