import * as fs from 'fs';
import * as path from 'path';
import { ImageInfo } from './types';
import { logger } from './logger';
import { delay } from './utils';

export async function downloadImages(
  images: ImageInfo[],
  outputDir: string,
  delayMs: number,
): Promise<ImageInfo[]> {
  const downloaded: ImageInfo[] = [];

  for (let i = 0; i < images.length; i++) {
    const img = images[i];
    const filename = `zdjecie${i + 1}.jpg`;
    const filepath = path.join(outputDir, filename);

    try {
      const response = await fetch(img.url);
      if (!response.ok) {
        logger.warn(`Failed to download image ${i + 1}: HTTP ${response.status}`);
        continue;
      }

      const buffer = Buffer.from(await response.arrayBuffer());
      fs.writeFileSync(filepath, buffer);

      downloaded.push({
        ...img,
        localFilename: filename,
      });

      logger.debug(`Downloaded image ${i + 1}/${images.length}: ${filename}`);
    } catch (err) {
      logger.warn(`Failed to download image ${i + 1}: ${err}`);
    }

    if (i < images.length - 1) {
      await delay(delayMs);
    }
  }

  logger.info(`Downloaded ${downloaded.length}/${images.length} images to ${outputDir}`);
  return downloaded;
}
