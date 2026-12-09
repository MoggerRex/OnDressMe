import { useEffect, useRef, useState } from 'react';
import { ArrowLeft, ArrowRight, Camera, Check, Palette, RotateCcw } from 'lucide-react';
import { analyzePhoto, requestResult } from '../../services/colorimetryApi.js';
import { prepareImage } from './prepareImage.js';
import { CONFIRM_QUESTIONS, QUESTIONS } from './questions.js';
import { TIPS } from './tips.js';
import { saveColorimetryResult, useColorimetryResult } from './useColorimetryResult.js';
import './ColorimetryFlow.css';

const TIP_SECONDS = 5;

const UNDERTONE_COPY = {
  Cálido: 'Your skin has more yellow pigments. Golden, earthy and warm tones look natural on you.',
  Frío: 'Your skin has more blue pigments. Clear, icy and cool tones look natural on you.',
  Neutro: 'No pigment clearly wins, so both warm and cool tones can work. Stay with balanced, medium-intensity colors.',
};

const LEANING_COPY = 'Your signals point to a neutral undertone that leans to one side. Colors from your closest season suit you best.';

const CONTRAST_LABEL = { Alto: 'High contrast', Medio: 'Medium contrast', 'Suave / Bajo': 'Soft contrast' };

const CONFIDENCE_COPY = {
  high: 'High confidence',
  medium: 'Medium confidence',
  low: 'Low confidence. For a sharper result, retake the photo by a window in natural light.',
};

const SEASON_MEANING = {
  Spring: 'Spring is warm and bright: fresh, golden, lively colors.',
  Summer: 'Summer is cool and delicate: soft, bluish, dusty colors.',
  Autumn: 'Autumn is warm and rich: earthy, golden, coppery colors.',
  Winter: 'Winter is cool and crisp: sharp, icy, high-contrast colors.',
};
const VARIANT_MEANING = {
  Light: 'The Light variant is the lightest of its season: delicate, luminous colors.',
  True: 'The True variant is the purest version of its season, with the clearest temperature.',
  Bright: 'The Bright variant is the most vivid of its season: clean, saturated colors.',
  Soft: 'The Soft variant is the most muted of its season: gentle, dusty colors.',
  Deep: 'The Deep variant is the darkest of its season: rich, deep colors.',
};
const UNDERTONE_MEANING = {
  Warm: 'Your skin has more yellow pigment. Golden, earthy colors look natural on you.',
  Cool: 'Your skin has more blue or pink pigment. Clear, icy and bluish colors look natural on you.',
  Neutral: 'No pigment clearly wins, so colors from both sides can work.',
  'Neutral-warm': 'Between warm and cool, leaning warm. Warm colors suit you most, and softened cool ones can work too.',
  'Neutral-cool': 'Between warm and cool, leaning cool. Cool colors suit you most, and softened warm ones can work too.',
};
const DEPTH_MEANING = 'Depth is how light or dark your overall coloring is (skin, hair and eyes). Deeper coloring carries darker, richer colors; lighter coloring carries lighter, softer ones.';
const INTENSITY_MEANING = 'Intensity is how vivid or muted the colors that suit you are. High means clean, saturated colors; low means soft, dusty ones. We estimate it from the contrast between your skin and your darkest features.';

function MeaningList({ result }) {
  const variantWord = (result.variant_name || '').split(' ')[0];
  const items = [
    ['Season', [SEASON_MEANING[result.season_name], VARIANT_MEANING[variantWord]].filter(Boolean).join(' ')],
    ['Undertone', UNDERTONE_MEANING[result.undertone_name]],
    ['Depth', result.traits ? `${result.traits.depth}. ${DEPTH_MEANING}` : null],
    ['Intensity', result.traits ? `${result.traits.chroma}. ${INTENSITY_MEANING}` : null],
  ].filter(([, text]) => text);
  return (
    <ul>
      {items.map(([label, text]) => (
        <li key={label}><strong>{label}:</strong> {text}</li>
      ))}
    </ul>
  );
}

function Swatch({ hex, label, size = 'md', avoid = false }) {
  return <span className={`cf-swatch cf-swatch-${size}${avoid ? ' is-avoid' : ''}`} style={{ backgroundColor: hex }} role="img" aria-label={label || hex} />;
}

// --- Pantallas ------------------------------------------------------------------------------------------------------

function Intro({ onStart }) {
  return (
    <div className="cf-card cf-intro">
      <span className="cf-intro-icon" aria-hidden="true"><Palette size={26} /></span>
      <h2>Find the colors that love you back</h2>
      <p>
        Upload one photo of your face and answer a few quick questions. We will work out your undertone, your season
        and your color palette.
      </p>
      <ol className="cf-steps">
        <li><span>1</span> Upload a photo of your face</li>
        <li><span>2</span> Answer {QUESTIONS.length} quick questions</li>
        <li><span>3</span> Get your colors</li>
      </ol>
      <button className="button button-outline" type="button" onClick={onStart}>
        Analyze colorimetry <ArrowRight size={16} />
      </button>
    </div>
  );
}

function Capture({ onPick, onCancel }) {
  return (
    <div className="cf-card cf-capture">
      <h2>Take a photo of your face</h2>
      <p>One clear close-up is all we need. For the best read:</p>
      <ul className="cf-photo-tips">
        <li>Stand by a window with natural light.</li>
        <li>Clean face, no makeup or filters.</li>
        <li>Pull your hair back so it does not cast shadows.</li>
        <li>Look straight at the camera, close enough to fill the frame.</li>
      </ul>
      <button className="button button-outline cf-pick" type="button" onClick={onPick}>
        <Camera size={18} /> Take or upload a photo
      </button>
      <button className="button button-outline cf-cancel" type="button" onClick={onCancel}>Cancel</button>
    </div>
  );
}

function PhotoStatus({ photo, state, onRetake }) {
  return (
    <div className={`cf-photo-status is-${state.status}`}>
      <img src={photo.url} alt="" />
      {state.status === 'pending' && <><span className="cf-mini-spinner" aria-hidden="true" /><span role="status">Analyzing your photo…</span></>}
      {state.status === 'done' && <><Check size={16} aria-hidden="true" /><span role="status">Photo analyzed</span></>}
      {state.status === 'error' && (
        <>
          <span role="alert">{state.message || 'We could not use this photo.'}</span>
          <button className="cf-link" type="button" onClick={onRetake}>Retake</button>
        </>
      )}
    </div>
  );
}

function Questions({ photo, photoState, question, index, total, lead, answers, onAnswer, onBack, onRetake }) {
  return (
    <div className="cf-card cf-questions">
      <PhotoStatus photo={photo} state={photoState} onRetake={onRetake} />
      <div className="cf-progress" role="progressbar" aria-valuemin={0} aria-valuemax={total} aria-valuenow={index + 1}>
        <span style={{ width: `${((index + 1) / total) * 100}%` }} />
      </div>
      <p className="cf-step-label">{lead ? 'Please confirm' : 'Question'} {index + 1} of {total}</p>
      {lead && <p className="cf-lead">{lead}</p>}
      <h2>{question.title}</h2>
      {question.hint && <p className="cf-hint">{question.hint}</p>}
      <div className="cf-options" role="radiogroup" aria-label={question.title}>
        {question.options.map((option) => {
          const selected = answers[question.id] === option.value;
          return (
            <button
              key={option.value}
              className={`cf-option${selected ? ' is-selected' : ''}`}
              type="button"
              role="radio"
              aria-checked={selected}
              onClick={() => onAnswer(question, option.value)}
            >
              {option.swatches && (
                <span className="cf-option-swatches" aria-hidden="true">
                  {option.swatches.map((hex) => <i key={hex} style={{ backgroundColor: hex }} />)}
                </span>
              )}
              <span className="cf-option-label">{option.label}</span>
              {selected && <Check size={16} aria-hidden="true" />}
            </button>
          );
        })}
      </div>
      <div className="cf-nav">
        {onBack && (
          <button className="cf-link" type="button" onClick={onBack}><ArrowLeft size={14} /> Back</button>
        )}
      </div>
    </div>
  );
}

// Consejo con puntos de avance. Se ve debajo de la tarjeta del formulario y en la pantalla de carga; cambia solo cada
// TIP_SECONDS o al tocarlo (el reloj vive en el flujo, así el consejo sigue igual al pasar de una pantalla a otra).
function TipBar({ tip, onNext }) {
  return (
    <aside className="cf-tipbar" onClick={onNext} aria-label="Colorimetry tips">
      <span className="cf-tipbar-label">Did you know?</span>
      <p className="cf-tipbar-text" key={tip}>{TIPS[tip]}</p>
      <div className="cf-dots" aria-hidden="true">
        {TIPS.map((text, index) => <i key={text} className={index === tip ? 'is-active' : ''} />)}
      </div>
      <span className="cf-tap-hint">Tap for another tip</span>
    </aside>
  );
}

// Aro de carga y, debajo, el consejo.
function Loading({ tip, onNext }) {
  return (
    <div className="cf-card cf-loading" onClick={onNext} role="presentation">
      <div className="cf-ring" aria-hidden="true" />
      <h2 role="status">Analyzing your colors…</h2>
      <p className="cf-tip-label">Did you know?</p>
      <p className="cf-tip" key={tip}>{TIPS[tip]}</p>
      <div className="cf-dots" aria-hidden="true">
        {TIPS.map((text, index) => <i key={text} className={index === tip ? 'is-active' : ''} />)}
      </div>
      <p className="cf-tap-hint">Tap anywhere for another tip</p>
    </div>
  );
}

function Problem({ message, actionLabel, onAction, onCancel }) {
  return (
    <div className="cf-card cf-problem" role="alert">
      <h2>That did not work</h2>
      <p>{message}</p>
      <button className="button button-outline" type="button" onClick={onAction}>
        <Camera size={16} /> {actionLabel}
      </button>
      <button className="button button-outline cf-cancel" type="button" onClick={onCancel}>Cancel</button>
    </div>
  );
}

function Result({ saved, onRetake, onTryInStudio, onFindInCloset }) {
  const { result } = saved;
  const [selectedColor, setSelectedColor] = useState(result.best_color.name);
  const chosen = result.palette.find((color) => color.name === selectedColor) || result.best_color;
  const balanced = result.balanced ?? result.neutral; // resultados guardados antes no traen 'balanced'
  const seasonLabel = result.variant_name || result.season_name; // guardados antes no traen variante
  const title = balanced ? 'Neutral' : seasonLabel;
  const detected = [
    { label: 'Skin', hex: result.detected?.skin },
    { label: 'Hair', hex: result.detected?.hair },
    { label: 'Eyes', hex: result.detected?.eyes },
  ];

  return (
    <div className="cf-result">
      <div className="season-card">
        <div className="season-card-copy">
          <h2>{title}</h2>
          <p>{result.description}</p>
          <div className="season-tags">
            <span>{result.undertone_name} undertone</span>
            {CONTRAST_LABEL[result.contrast] && <span>{CONTRAST_LABEL[result.contrast]}</span>}
          </div>
        </div>
        <div className="season-art" aria-hidden="true">
          <span className="season-orbit orbit-one" />
          <span className="season-orbit orbit-two" />
          <span className="season-orbit orbit-three" />
          <span className="season-sun" style={{ background: result.best_color.hex }} />
        </div>
      </div>

      <section className="cf-section" aria-labelledby="cf-best">
        <h3 id="cf-best">Your signature color</h3>
        <div className="cf-best">
          <Swatch hex={result.best_color.hex} label={result.best_color.name} size="xl" />
          <div>
            <strong>{result.best_color.name}</strong>
            <span>{result.best_color.hex.toUpperCase()}</span>
            <p>{result.best_color_note || 'A standout from your palette. Start here when you are unsure.'}</p>
          </div>
        </div>
      </section>

      <section className="cf-section" aria-labelledby="cf-season">
        <h3 id="cf-season">Your season and undertone</h3>
        <dl className="cf-facts">
          <div><dt>Season</dt><dd>{balanced ? `Neutral, closest to ${seasonLabel}` : seasonLabel}</dd></div>
          <div><dt>Undertone</dt><dd>{result.undertone_name}</dd></div>
          {result.traits && <div><dt>Depth</dt><dd>{result.traits.depth}</dd></div>}
          {result.traits && <div><dt>Intensity</dt><dd>{result.traits.chroma}</dd></div>}
        </dl>
        <p>{result.undertone_strength === 'leaning' ? LEANING_COPY : UNDERTONE_COPY[result.undertone]}</p>
        <p className={`cf-confidence is-${result.confidence_label}`}>{CONFIDENCE_COPY[result.confidence_label]}</p>
        <details className="cf-why">
          <summary>Why this result?</summary>
          <ul>
            {result.reasons.map((reason) => (
              <li key={`${reason.source}-${reason.text}`} className={`leans-${reason.leans}`}>
                {reason.text}
              </li>
            ))}
          </ul>
        </details>
        <details className="cf-why">
          <summary>What does this mean?</summary>
          <MeaningList result={result} />
        </details>
      </section>

      {result.drape && (
        <section className="cf-section" aria-labelledby="cf-drape">
          <h3 id="cf-drape">Your virtual drape test</h3>
          <p>
            We held six colors up to the skin of your face, in code, the way you would hold scarves against it. Longer
            bars mean your skin harmonizes more with that color.
          </p>
          <p className="cf-drape-verdict">
            {result.drape.verdict === 'balanced'
              ? 'Both groups harmonize about the same with your skin, so you can borrow from either side.'
              : result.drape.verdict === 'warm'
                ? 'Your skin harmonizes more with the warm group.'
                : 'Your skin harmonizes more with the cool group.'}
          </p>
          {[['cool', 'White, black and fuchsia'], ['warm', 'Beige, brown and orange']].map(([group, label]) => (
            <div key={group} className={`cf-drape-group${result.drape.verdict === group ? ' is-preferred' : ''}`}>
              <div className="cf-drape-head">
                <strong>{label}</strong>
                {result.drape.verdict === group && <span>Better match</span>}
                {result.drape.verdict === 'balanced' && <span>Balanced match</span>}
              </div>
              <ul>
                {result.drape[group].drapes.map((drape) => (
                  <li key={drape.name}>
                    <Swatch hex={drape.hex} label={drape.name} size="md" />
                    <span className="cf-drape-bar" aria-hidden="true"><i style={{ width: `${Math.round(drape.harmony * 100)}%` }} /></span>
                    <small>{drape.name}</small>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </section>
      )}

      <section className="cf-section" aria-labelledby="cf-palette">
        <h3 id="cf-palette">Your color palette</h3>
        <div className="cf-palette">
          {result.palette.map((color) => (
            <button
              key={color.name}
              className={`cf-palette-color${chosen.name === color.name ? ' is-selected' : ''}`}
              type="button"
              aria-pressed={chosen.name === color.name}
              onClick={() => setSelectedColor(color.name)}
            >
              <Swatch hex={color.hex} label={color.name} size="lg" />
              <span>{color.name}</span>
            </button>
          ))}
        </div>
        <p className="cf-chosen"><strong>{chosen.name}</strong> {chosen.hex.toUpperCase()}</p>
      </section>

      {result.avoid?.length > 0 && (
        <section className="cf-section" aria-labelledby="cf-avoid">
          <h3 id="cf-avoid">Colors to avoid</h3>
          <p>
            {result.avoid_note || 'These tend to wash you out or clash with your undertone.'} If you love one, wear it away from your face.
          </p>
          <div className="cf-palette cf-avoid">
            {result.avoid.map((color) => (
              <div key={color.name} className="cf-palette-color">
                <Swatch hex={color.hex} label={`${color.name}, a color to avoid`} size="lg" avoid />
                <span>{color.name}</span>
              </div>
            ))}
          </div>
        </section>
      )}

      <section className="cf-section" aria-labelledby="cf-makeup">
        <h3 id="cf-makeup">Your makeup undertone</h3>
        <div className="cf-makeup">
          <strong>{result.makeup.undertone}</strong>
          <p>{result.makeup.foundation}</p>
          <div className="cf-chips" aria-label="Lip colors"><span>Lips</span>{result.makeup.lips.map((name) => <em key={name}>{name}</em>)}</div>
          <div className="cf-chips" aria-label="Eye colors"><span>Eyes</span>{result.makeup.eyes.map((name) => <em key={name}>{name}</em>)}</div>
        </div>
      </section>

      <section className="cf-section" aria-labelledby="cf-detected">
        <h3 id="cf-detected">What we detected</h3>
        <ul className="cf-detected">
          {detected.map(({ label, hex }) => (
            <li key={label}>
              {hex ? <Swatch hex={hex} label={`${label} color`} size="md" /> : <span className="cf-swatch cf-swatch-md is-empty" aria-hidden="true">?</span>}
              <span>{label}</span>
              {!hex && <small>Not clear in the photo</small>}
              {hex && result.detected?.confirmed?.includes(label.toLowerCase()) && <small>Confirmed by you</small>}
            </li>
          ))}
        </ul>
      </section>

      <p className="cf-disclaimer">These are recommendations, not rules. Wear whatever makes you feel great.</p>

      <div className="color-actions">
        <button className="button button-outline" type="button" onClick={onTryInStudio}>
          Try these in Studio <ArrowRight size={16} />
        </button>
        <button className="button button-outline" type="button" onClick={() => onFindInCloset(chosen)}>
          <Palette size={15} /> Find {chosen.name} in my closet
        </button>
        <button className="button button-outline" type="button" onClick={onRetake}>
          <RotateCcw size={15} /> Retake analysis
        </button>
      </div>
    </div>
  );
}

// --- Flujo ------------------------------------------------------------------------------------------------------------

// Analizar colorimetría: foto -> formulario (mientras la foto se analiza) -> carga con consejos si hace falta -> resultado.
export default function ColorimetryFlow({ onTryInStudio, onFindInCloset }) {
  const saved = useColorimetryResult();
  const [started, setStarted] = useState(false);
  const [photo, setPhoto] = useState(null); // { url }
  const [photoState, setPhotoState] = useState({ status: 'idle', features: null });
  const [step, setStep] = useState(0);
  const [answers, setAnswers] = useState({});
  const [answersDone, setAnswersDone] = useState(false);
  const [confirmed, setConfirmed] = useState([]); // confirmaciones ya contestadas (ojos, cabello, piel)
  const [resultError, setResultError] = useState('');
  const [attempt, setAttempt] = useState(0); // sube para pedir de nuevo el resultado
  const [tip, setTip] = useState(0); // consejo que se está mostrando
  const inputRef = useRef(null);
  const photoRequest = useRef({ id: 0, controller: null });
  const advanceTimer = useRef(null);
  const photoUrlRef = useRef(null);

  function releasePhoto() {
    if (photoUrlRef.current) URL.revokeObjectURL(photoUrlRef.current);
    photoUrlRef.current = null;
  }

  // Al salir de la pantalla: se cancelan las peticiones y se suelta la foto.
  useEffect(() => () => {
    photoRequest.current.controller?.abort();
    clearTimeout(advanceTimer.current);
    releasePhoto();
  }, []);

  function begin() {
    photoRequest.current.controller?.abort();
    releasePhoto();
    setPhoto(null);
    setPhotoState({ status: 'idle', features: null });
    setStep(0);
    setAnswers({});
    setAnswersDone(false);
    setConfirmed([]);
    setResultError('');
    setStarted(true);
  }

  function cancel() {
    photoRequest.current.controller?.abort();
    clearTimeout(advanceTimer.current);
    releasePhoto();
    setPhoto(null);
    setStarted(false);
  }

  async function handlePhoto(event) {
    const file = event.target.files?.[0];
    event.target.value = '';
    if (!file) return;
    if (!file.type.startsWith('image/')) {
      setPhotoState({ status: 'error', features: null, message: 'Choose an image file.' });
      return;
    }

    photoRequest.current.controller?.abort();
    const controller = new AbortController();
    const id = photoRequest.current.id + 1;
    photoRequest.current = { id, controller };

    releasePhoto();
    photoUrlRef.current = URL.createObjectURL(file);
    setPhoto({ url: photoUrlRef.current });
    setPhotoState({ status: 'pending', features: null });
    setResultError('');

    try {
      const features = await analyzePhoto(await prepareImage(file), controller.signal);
      if (photoRequest.current.id === id) setPhotoState({ status: 'done', features });
    } catch (error) {
      if (error?.name === 'AbortError' || photoRequest.current.id !== id) return;
      setPhotoState({ status: 'error', features: null, message: error instanceof Error ? error.message : 'Unable to analyze this photo.' });
    }
  }

  function answer(question, value) {
    setAnswers((current) => ({ ...current, [question.id]: value }));
    clearTimeout(advanceTimer.current);
    if (question.key) {
      // confirmación de algo que la foto no leyó bien
      advanceTimer.current = setTimeout(() => setConfirmed((current) => [...current, question.key]), 180);
    } else if (step === QUESTIONS.length - 1) {
      advanceTimer.current = setTimeout(() => setAnswersDone(true), 180);
    } else {
      advanceTimer.current = setTimeout(() => setStep((current) => current + 1), 180);
    }
  }

  // Lo que la foto no alcanzó a leer (ojos, cabello, piel) y todavía falta confirmar.
  const photoFeatures = photoState.features;
  const toConfirm = answersDone && photoState.status === 'done'
    ? CONFIRM_QUESTIONS.filter((q) => (photoFeatures?.missing || []).includes(q.key) && !confirmed.includes(q.key) && q.needed(answers))
    : [];
  const confirmTotal = toConfirm.length + confirmed.length;

  // Cuando ya se contestó todo y la foto terminó: se piden las reglas y se muestra el resultado.
  useEffect(() => {
    if (!answersDone || photoState.status !== 'done' || toConfirm.length > 0) return undefined;
    const controller = new AbortController();
    requestResult(photoFeatures, answers, controller.signal)
      .then((result) => {
        saveColorimetryResult(result);
        releasePhoto();
        setPhoto(null);
        setStarted(false);
      })
      .catch((error) => {
        if (error?.name === 'AbortError') return;
        setResultError(error instanceof Error ? error.message : 'Unable to get your result.');
      });
    return () => controller.abort();
    // answers no cambia una vez que se termina el formulario
  }, [answersDone, photoState.status, photoFeatures, toConfirm.length, attempt]); // eslint-disable-line react-hooks/exhaustive-deps

  // El consejo cambia solo cada TIP_SECONDS mientras se hace el análisis; al tocarlo, el reloj empieza de nuevo.
  const showingTips = started && Boolean(photo);
  useEffect(() => {
    if (!showingTips) return undefined;
    const timer = setTimeout(() => setTip((current) => (current + 1) % TIPS.length), TIP_SECONDS * 1000);
    return () => clearTimeout(timer);
  }, [tip, showingTips]);
  const nextTip = () => setTip((current) => (current + 1) % TIPS.length);

  const picker = (
    <input ref={inputRef} className="sr-only" type="file" accept="image/*" onChange={handlePhoto} />
  );
  const openPicker = () => inputRef.current?.click();

  let screen;
  if (!started) {
    screen = saved
      ? <Result saved={saved} onRetake={begin} onTryInStudio={onTryInStudio} onFindInCloset={onFindInCloset} />
      : <Intro onStart={begin} />;
  } else if (!photo) {
    screen = (
      <>
        <Capture onPick={openPicker} onCancel={cancel} />
        {photoState.status === 'error' && <p className="inline-notice error-notice" role="alert">{photoState.message}</p>}
      </>
    );
  } else if (!answersDone) {
    screen = (
      <>
      <Questions
        photo={photo}
        photoState={photoState}
        question={QUESTIONS[step]}
        index={step}
        total={QUESTIONS.length}
        answers={answers}
        onAnswer={answer}
        onBack={step > 0 ? () => setStep((current) => Math.max(0, current - 1)) : undefined}
        onRetake={openPicker}
      />
      <TipBar tip={tip} onNext={nextTip} />
      </>
    );
  } else if (photoState.status === 'error') {
    screen = <Problem message={photoState.message} actionLabel="Retake photo" onAction={openPicker} onCancel={cancel} />;
  } else if (toConfirm.length > 0) {
    screen = (
      <>
      <Questions
        photo={photo}
        photoState={photoState}
        question={toConfirm[0]}
        index={confirmed.length}
        total={confirmTotal}
        lead={toConfirm[0].lead}
        answers={answers}
        onAnswer={answer}
        onRetake={openPicker}
      />
      <TipBar tip={tip} onNext={nextTip} />
      </>
    );
  } else if (resultError) {
    screen = (
      <Problem
        message={resultError}
        actionLabel="Try again"
        onAction={() => { setResultError(''); setAttempt((current) => current + 1); }}
        onCancel={cancel}
      />
    );
  } else {
    screen = <Loading tip={tip} onNext={nextTip} />;
  }

  return <div className="cf">{screen}{picker}</div>;
}
