/*
 * Copyright 2026 DATA @ UHN. See the NOTICE file
 * distributed with this work for additional information
 * regarding copyright ownership.
 *
 * Licensed under the Apache License, Version 2.0 (the "License");
 * you may not use this file except in compliance with the License.
 * You may obtain a copy of the License at
 *
 *     http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing, software
 * distributed under the License is distributed on an "AS IS" BASIS,
 * WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
 * See the License for the specific language governing permissions and
 * limitations under the License.
 */

import { createHash } from "crypto";
import path from "path";
import { fileURLToPath } from "url";

import webpack from "webpack";

const __dirname = path.dirname(fileURLToPath(import.meta.url));

// Where IAP serves frontend files from, and this build's own folder within it
const RESOURCES_PATH = "/libs/iap/resources/";
const FOLDER = "fd";

// The components a page loads by name, as `asset:iap-fd.<Name>.js`, and the source each is built from
const ASSET_PREFIX = "iap-fd";
const COMPONENTS = {
  HelloWidget: "./src/HelloWidget.tsx",
};

// The packages IAP's pages share: this build takes them from the page and bundles no copy of its own. The list is
// SHARED_PACKAGES in IAP's webpack configuration.
const SHARED_PACKAGES = [
  "react", "react-dom",
  "@emotion/react", "@emotion/styled", "@emotion/cache",
  "@mui/system", "@mui/styled-engine", "@mui/private-theming",
];
const SHARED = Object.fromEntries(SHARED_PACKAGES.flatMap(name =>
  [ name, `${name}/` ].map(key => [ key, { singleton: true, import: false } ])));

// A file name carrying its content's hash, which IAP serves as never changing
const hashedName = (name, content) =>
  `${FOLDER}/${name}.${createHash("sha256").update(content).digest("hex").slice(0, 20)}.js`;

// A component as the asset manager loads it: a plain module that joins the page's shared modules, then hands over
// the component the container exposes
const componentModule = (container, component) => [
  `import * as container from "./${path.basename(container)}";`,
  "await container.init(globalThis.iapSharedModules);",
  `export default (await container.get("./${component}"))().default;`,
  "",
].join("\n");

// Marks a file written here as finished. The minimizer would otherwise take it up, and read it as a script, which an
// import and a top-level await are not.
const AS_WRITTEN = { minimized: true };

// Emits a module for each component, and an assets.json naming them, which joins IAP's own property by property
function emitComponentModules(compilation) {
  const container = Object.keys(compilation.assets).find(name => name.startsWith(`${FOLDER}/remoteEntry.`));
  const assets = Object.fromEntries(Object.keys(COMPONENTS).map(component => {
    const content = componentModule(container, component);
    const file = hashedName(component, content);
    compilation.emitAsset(file, new webpack.sources.RawSource(content), AS_WRITTEN);
    return [ `${ASSET_PREFIX}.${component}.js`, file ];
  }));
  compilation.emitAsset("assets.json", new webpack.sources.RawSource(`${JSON.stringify(assets, null, 2)}\n`),
    AS_WRITTEN);
}

// After the hashes are final, since each module names the container's hashed file
const componentModules = {
  apply: compiler => compiler.hooks.thisCompilation.tap("Component modules", compilation =>
    compilation.hooks.processAssets.tap(
      { name: "Component modules", stage: webpack.Compilation.PROCESS_ASSETS_STAGE_REPORT },
      () => emitComponentModules(compilation))),
};

export default {
  mode: "development",
  devtool: "source-map",
  experiments: {
    outputModule: true,
  },
  entry: {},
  output: {
    clean: true,
    path: path.join(__dirname, "dist/SLING-INF/content", RESOURCES_PATH),
    publicPath: RESOURCES_PATH,
    filename: `${FOLDER}/[name].[contenthash].js`,
    chunkFilename: `${FOLDER}/[name].[contenthash].js`,
  },
  module: {
    rules: [
      {
        test: /\.(js|jsx|ts|tsx)$/,
        exclude: /node_modules/,
        use: "babel-loader",
      },
    ],
  },
  resolve: {
    extensions: [ ".js", ".jsx", ".ts", ".tsx", "..." ],
  },
  optimization: {
    // Hash each file's final bytes, so that a changed file always gets a new name
    realContentHash: true,
  },
  plugins: [
    new webpack.container.ModuleFederationPlugin({
      name: "iapfd",
      filename: `${FOLDER}/remoteEntry.[contenthash].js`,
      library: { type: "module" },
      exposes: Object.fromEntries(Object.entries(COMPONENTS).map(([ name, source ]) => [ `./${name}`, source ])),
      shared: SHARED,
    }),
    componentModules,
  ],
};
