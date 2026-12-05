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

import { useState } from "react";

import { Slider, Stack, Typography } from "@mui/material";

// A test widget for the dashboard, showing that a component built in this project runs on IAP's pages as one of
// their own. Its state works, and its slider, which IAP's own pages never use, takes the page's theme.
function HelloWidget() {
  const [ enthusiasm, setEnthusiasm ] = useState(1);

  return (
    <Stack sx={{ alignItems: "center" }}>
      <Typography variant="h5" component="p">Hello, world{"!".repeat(enthusiasm)}</Typography>
      <Slider
        aria-label="Enthusiasm"
        value={enthusiasm}
        min={0}
        max={5}
        step={1}
        marks
        onChange={(_event, value) => setEnthusiasm(value)}
      />
    </Stack>
  );
}

export default HelloWidget;
