// Al abrir la cuenta: trae foto, banner, color y colorimetría guardados, y deja la copia de este navegador igual.
import { writeColorimetryResult, readColorimetryResult } from '../features/colorimetry/useColorimetryResult.js';
import { readProfileCardColor, writeProfileCardColor } from '../features/profile-card/profileCardColor.js';
import { getProfileExtras, profileImageUrl, saveCloudBannerColor, saveCloudColorimetry } from './cloudStore.js';

const OWNER_KEY = 'ondressme.profile-owner'; // de qué cuenta es la copia de este navegador

export async function syncProfile(accountId) {
  const owner = localStorage.getItem(OWNER_KEY);
  if (owner && owner !== accountId) {
    // otra cuenta en el mismo navegador: no hereda lo de la anterior
    writeProfileCardColor(null);
    writeColorimetryResult(null);
    localStorage.setItem(OWNER_KEY, accountId);
  }
  const saved = await getProfileExtras();

  const localColor = readProfileCardColor();
  if (!owner && localColor && !saved.bannerColor && !saved.banner) {
    await saveCloudBannerColor(localColor); // elegido antes de que se guardara en la cuenta
  } else {
    writeProfileCardColor(saved.bannerColor);
  }

  const localResult = readColorimetryResult();
  if (saved.colorimetry) writeColorimetryResult(saved.colorimetry);
  else if (localResult) await saveCloudColorimetry(localResult).catch(() => {}); // las tiendas no tienen colorimetría

  localStorage.setItem(OWNER_KEY, accountId);
  return { photo: profileImageUrl('photo', saved.photo), banner: profileImageUrl('banner', saved.banner) };
}
