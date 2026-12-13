// Zip code -> neighborhood name, for the location chip under search replies.
// Covers the zips in the backend's SURROUNDING_ZIP_MAP plus a few more; any other zip shows as the number.
// Many zips span several neighborhoods: the name is the best-known one, not an exact boundary.
export const NEIGHBORHOODS: Record<string, string> = {
  '19102': 'Center City',
  '19103': 'Rittenhouse',
  '19104': 'University City',
  '19106': 'Old City',
  '19107': 'Chinatown / Wash West',
  '19111': 'Fox Chase',
  '19118': 'Chestnut Hill',
  '19119': 'Mount Airy',
  '19121': 'Brewerytown',
  '19122': 'South Kensington',
  '19123': 'Northern Liberties',
  '19125': 'Fishtown',
  '19127': 'Manayunk',
  '19128': 'Roxborough',
  '19130': 'Fairmount',
  '19131': 'Wynnefield',
  '19134': 'Port Richmond',
  '19143': 'Cedar Park',
  '19144': 'Germantown',
  '19145': 'Point Breeze',
  '19146': 'Graduate Hospital',
  '19147': 'Queen Village / Bella Vista',
  '19148': 'East Passyunk',
}

// "Rittenhouse, Center City" for ["19103", "19102"]; unknown zips appear as themselves; no duplicates
export function neighborhoodLabel(postalCodes: string[]): string {
  const names: string[] = []
  for (const code of postalCodes) {
    const name = NEIGHBORHOODS[code] ?? code
    if (!names.includes(name)) names.push(name)
  }
  return names.join(', ')
}
