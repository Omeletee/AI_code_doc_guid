const ts = require('typescript');
const fs = require('fs');
const path = require('path');

function normalizePath(p) {
    return p.replace(/\\/g, '/');
}

function analyzeFile(filePath) {
  try {
    const code = fs.readFileSync(filePath, 'utf-8');
    const sourceFile = ts.createSourceFile(
      filePath,
      code,
      ts.ScriptTarget.Latest,
      true
    );

    const symbols = [];
    const imports = [];

    function visit(node) {
      // Classes
      if (ts.isClassDeclaration(node) && node.name) {
        symbols.push({
          name: node.name.text,
          kind: 'class',
          line: sourceFile.getLineAndCharacterOfPosition(node.getStart()).line + 1,
          character: sourceFile.getLineAndCharacterOfPosition(node.getStart()).character
        });
      }
      // Functions
      else if (ts.isFunctionDeclaration(node) && node.name) {
        symbols.push({
          name: node.name.text,
          kind: 'function',
          line: sourceFile.getLineAndCharacterOfPosition(node.getStart()).line + 1,
          character: sourceFile.getLineAndCharacterOfPosition(node.getStart()).character
        });
      }
      // Methods
      else if (ts.isMethodDeclaration(node) && node.name) {
         if (ts.isIdentifier(node.name)) {
             symbols.push({
                name: node.name.text,
                kind: 'method',
                line: sourceFile.getLineAndCharacterOfPosition(node.getStart()).line + 1,
                character: sourceFile.getLineAndCharacterOfPosition(node.getStart()).character
             });
         }
      }
      // Variables (const/let) - only top level exported ones ideally
      else if (ts.isVariableStatement(node)) {
         node.declarationList.declarations.forEach(decl => {
             if (ts.isIdentifier(decl.name)) {
                 symbols.push({
                    name: decl.name.text,
                    kind: 'variable',
                    line: sourceFile.getLineAndCharacterOfPosition(decl.getStart()).line + 1,
                    character: sourceFile.getLineAndCharacterOfPosition(decl.getStart()).character
                 });
             }
         });
      }
      
      // Imports
      if (ts.isImportDeclaration(node)) {
          if (node.moduleSpecifier && ts.isStringLiteral(node.moduleSpecifier)) {
              imports.push({
                  module: node.moduleSpecifier.text,
                  line: sourceFile.getLineAndCharacterOfPosition(node.getStart()).line + 1
              });
          }
      }

      ts.forEachChild(node, visit);
    }

    visit(sourceFile);

    return { symbols, imports };
  } catch (e) {
    console.error(`Error analyzing ${filePath}: ${e.message}`);
    return { symbols: [], imports: [], error: e.message };
  }
}

function findReferences(filePath, line, character) {
    try {
        filePath = normalizePath(filePath);
        const rootPath = normalizePath(path.dirname(filePath)); 
        const configPath = ts.findConfigFile(rootPath, ts.sys.fileExists, "tsconfig.json");
        
        let options = {};
        let fileNames = [filePath];
        
        if (configPath) {
            const configFile = ts.readConfigFile(configPath, ts.sys.readFile);
            const parsedConfig = ts.parseJsonConfigFileContent(configFile.config, ts.sys, normalizePath(path.dirname(configPath)));
            options = parsedConfig.options;
            fileNames = parsedConfig.fileNames.map(normalizePath);
        }

        const servicesHost = {
            getScriptFileNames: () => fileNames,
            getScriptVersion: (fileName) => "0", 
            getScriptSnapshot: (fileName) => {
                const p = normalizePath(fileName);
                if (!fs.existsSync(p)) return undefined;
                return ts.ScriptSnapshot.fromString(fs.readFileSync(p).toString());
            },
            getCurrentDirectory: () => rootPath,
            getCompilationSettings: () => options,
            getDefaultLibFileName: (options) => ts.getDefaultLibFilePath(options),
            fileExists: ts.sys.fileExists,
            readFile: ts.sys.readFile,
            readDirectory: ts.sys.readDirectory,
            directoryExists: ts.sys.directoryExists,
            getDirectories: ts.sys.getDirectories,
        };

        const service = ts.createLanguageService(servicesHost, ts.createDocumentRegistry());
        
        const program = service.getProgram();
        const sourceFile = program.getSourceFile(filePath);
        
        if (!sourceFile) {
            console.error(`Files in program: ${program.getSourceFiles().map(f => f.fileName).join(', ')}`);
            console.error(`Looking for: ${filePath}`);
            return { error: "Source file not found in program" };
        }

        const position = sourceFile.getPositionOfLineAndCharacter(line - 1, character);
        const refs = service.getReferencesAtPosition(filePath, position);
        
        if (!refs) return [];

        return refs.map(ref => ({
            path: ref.fileName,
            line: program.getSourceFile(ref.fileName).getLineAndCharacterOfPosition(ref.textSpan.start).line + 1,
            character: program.getSourceFile(ref.fileName).getLineAndCharacterOfPosition(ref.textSpan.start).character,
            code: ref.isDefinition ? "Definition" : "Reference"
        }));

    } catch (e) {
        console.error(`Error finding references: ${e.message}`);
        return { error: e.message };
    }
}

module.exports = { analyzeFile, findReferences };
