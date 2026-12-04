// Formulario corto: solo lo que la foto no puede medir. Todo es de selección (sin texto libre) y cada pregunta trae una
// salida honesta ("no sé") para que nadie tenga que adivinar. Los valores son los que entiende el backend
// (backend/app/schemas/colorimetry.py). Origen de cada prueba: documento de colorimetría (video de Kelvin Siso).
export const QUESTIONS = [
  {
    id: 'veins',
    title: 'Are your veins more green or blue?',
    hint: 'Look at the inside of your wrist in natural light.',
    options: [
      { value: 'green', label: 'More green', swatches: ['#6f8f5a'] },
      { value: 'blue', label: 'More blue', swatches: ['#4a67a8'] },
      { value: 'mixed', label: 'A bit of both' },
      { value: 'unsure', label: "I can't tell" },
    ],
  },
  {
    id: 'tan_color',
    title: 'What color is your tan?',
    hint: 'Think of your skin after a few days in the sun.',
    options: [
      { value: 'golden', label: 'Bright and golden', swatches: ['#c99a4b'] },
      { value: 'matte', label: 'Matte or muted', swatches: ['#a28a78'] },
      { value: 'none', label: 'I barely tan, I just turn pink or red', swatches: ['#e8998d'] },
      { value: 'unsure', label: "I'm not sure" },
    ],
  },
  {
    id: 'sun_reaction',
    title: 'How does your skin react to the sun?',
    options: [
      { value: 'tans_fast', label: 'I tan quickly and deeply' },
      { value: 'tans_some', label: 'I tan a little' },
      { value: 'burns', label: 'I burn and turn red, and barely tan' },
      { value: 'unsure', label: "I'm not sure" },
    ],
  },
  {
    id: 'freckles',
    title: 'Do you have freckles?',
    options: [
      { value: 'none', label: 'No freckles' },
      { value: 'dark_brown', label: 'Yes, dark brown', swatches: ['#6b4430'] },
      { value: 'light_orange', label: 'Yes, light or orange-ish', swatches: ['#d99a6c'] },
    ],
  },
  {
    id: 'grey_hair',
    title: 'When did your gray hair show up?',
    options: [
      { value: 'early', label: 'Early, when I was young' },
      { value: 'late', label: 'Late, as an adult' },
      { value: 'none_yet', label: "I don't have gray hair yet" },
    ],
  },
  {
    id: 'hair_color',
    title: 'What is your natural hair color?',
    hint: 'The one you were born with, not dye.',
    options: [
      { value: 'black', label: 'Black', swatches: ['#1d1a1a'] },
      { value: 'dark_brown', label: 'Dark brown', swatches: ['#3d2a20'] },
      { value: 'light_brown', label: 'Light brown', swatches: ['#7b5a3e'] },
      { value: 'blonde', label: 'Blonde', swatches: ['#d6b878'] },
      { value: 'red', label: 'Red or copper', swatches: ['#a4502d'] },
      { value: 'gray_white', label: 'Mostly gray or white', swatches: ['#c9c9c9'] },
      { value: 'unsure', label: "I'm not sure" },
    ],
  },
];

// Confirmaciones: solo se piden, al terminar el formulario, las que la foto no alcanzó a leer (el backend las lista en
// `features.missing`). `needed` decide si aún hace falta preguntarla según lo ya contestado.
export const CONFIRM_QUESTIONS = [
  {
    key: 'eyes',
    id: 'eye_color',
    lead: "We couldn't read your eye color clearly in the photo.",
    title: 'What color are your eyes?',
    hint: 'Look at the ring around your pupil in natural light.',
    needed: () => true,
    options: [
      { value: 'black', label: 'Black or very dark', swatches: ['#1d1a1a'] },
      { value: 'brown', label: 'Brown', swatches: ['#5a3825'] },
      { value: 'hazel', label: 'Hazel, amber or golden', swatches: ['#8a6a3a'] },
      { value: 'green', label: 'Green', swatches: ['#5e7f4f'] },
      { value: 'blue', label: 'Blue', swatches: ['#4f7fb3'] },
      { value: 'gray', label: 'Gray', swatches: ['#8a96a0'] },
    ],
  },
  {
    key: 'hair',
    id: 'hair_color',
    lead: "We couldn't see your hair clearly in the photo.",
    title: 'What is your natural hair color?',
    hint: 'The one you were born with, not dye.',
    needed: (answers) => !answers.hair_color || answers.hair_color === 'unsure',
    options: [
      { value: 'black', label: 'Black', swatches: ['#1d1a1a'] },
      { value: 'dark_brown', label: 'Dark brown', swatches: ['#3d2a20'] },
      { value: 'light_brown', label: 'Light brown', swatches: ['#7b5a3e'] },
      { value: 'blonde', label: 'Blonde', swatches: ['#d6b878'] },
      { value: 'red', label: 'Red or copper', swatches: ['#a4502d'] },
      { value: 'gray_white', label: 'Mostly gray or white', swatches: ['#c9c9c9'] },
    ],
  },
  {
    key: 'skin_tone',
    id: 'skin_tone',
    lead: 'Your photo came out too dark or too bright to read your skin tone well.',
    title: 'How would you describe your skin tone?',
    needed: () => true,
    options: [
      { value: 'very_fair', label: 'Very fair', swatches: ['#f3dccb'] },
      { value: 'fair', label: 'Fair', swatches: ['#e8c4a5'] },
      { value: 'medium', label: 'Medium', swatches: ['#c99a76'] },
      { value: 'tan_olive', label: 'Tan or olive', swatches: ['#a8774f'] },
      { value: 'deep', label: 'Deep', swatches: ['#6b4631'] },
    ],
  },
];
