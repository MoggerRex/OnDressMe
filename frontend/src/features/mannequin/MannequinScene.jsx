import { Suspense, useCallback, useEffect, useRef, useState } from 'react';
import { Canvas, useFrame, useThree } from '@react-three/fiber';
import { ContactShadows, Environment, OrbitControls, useGLTF } from '@react-three/drei';
import useObjectUrl from '../../hooks/useObjectUrl';
import { applyLayers, hideBodyUnderShoes } from './layers';

// The SAM 3D body is in metres (about 1.7 m); the drawn mannequin is about 2.8 units tall.
const AVATAR_SCALE = 1.65;
const pendingDisposals = new WeakMap();

function disposeScene(scene) {
  scene.traverse((object) => {
    object.geometry?.dispose();
    for (const material of [object.material].flat().filter(Boolean)) {
      for (const value of Object.values(material)) if (value?.isTexture) value.dispose();
      material.dispose();
    }
  });
}

// A GLB released a moment after it leaves the scene (StrictMode replays effects).
function useDisposableGltf(url) {
  const { scene } = useGLTF(url);
  useEffect(() => {
    clearTimeout(pendingDisposals.get(scene));
    pendingDisposals.delete(scene);
    return () => {
      pendingDisposals.set(scene, setTimeout(() => {
        pendingDisposals.delete(scene);
        useGLTF.clear(url);
        disposeScene(scene);
      }, 0));
    };
  }, [scene, url]);
  return scene;
}

function LoadedGltf({ url, onLoaded, onScene }) {
  const scene = useDisposableGltf(url);
  useEffect(() => { onLoaded?.(); }, [onLoaded, scene]);
  useEffect(() => {
    onScene?.(scene);
    return () => onScene?.(null);
  }, [onScene, scene]);
  return <primitive object={scene} dispose={null} />;
}

function GarmentModel({ id, blob, onLoaded, onScene }) {
  const url = useObjectUrl(blob);
  const loaded = useCallback(() => onLoaded?.(id), [id, onLoaded]);
  const scene = useCallback((value) => onScene(id, value), [id, onScene]);
  return url ? <LoadedGltf url={url} onLoaded={loaded} onScene={scene} /> : null;
}

// The user's SAM 3D body with the garments of their wardrobe that are worn.
export function Avatar({ url, garments, onGarmentLoaded }) {
  // Loaded garment scenes by id: a higher layer hides what it covers of a lower one.
  const [scenes, setScenes] = useState({});
  const handleScene = useCallback((id, scene) => {
    setScenes((current) => {
      if (current[id] === (scene || undefined)) return current;
      const rest = { ...current };
      delete rest[id];
      return scene ? { ...rest, [id]: scene } : rest;
    });
  }, []);
  // The body itself: under the shoes it is not drawn, whether or not it touches them.
  const [bodyScene, setBodyScene] = useState(null);
  const worn = garments.map((garment) => `${garment.id}:${garment.type}`).join('|');
  useEffect(() => {
    applyLayers(worn.split('|').map((entry) => entry.split(':'))
      .filter(([id]) => scenes[id])
      .map(([id, type]) => ({ type, scene: scenes[id] })));
    if (bodyScene) {
      hideBodyUnderShoes(bodyScene, worn.split('|').map((entry) => entry.split(':'))
        .filter(([id, type]) => type === 'shoes' && scenes[id])
        .map(([id]) => scenes[id]));
    }
  }, [worn, scenes, bodyScene]);

  return (
    <group scale={AVATAR_SCALE}>
      <Suspense fallback={null}><LoadedGltf url={url} onScene={setBodyScene} /></Suspense>
      {garments.map((garment) => (
        <Suspense key={garment.id} fallback={null}>
          <GarmentModel id={garment.id} blob={garment.blob} onLoaded={onGarmentLoaded} onScene={handleScene} />
        </Suspense>
      ))}
    </group>
  );
}

export function Mannequin({ shirtColor, pantsColor, accessoryColor, shoesColor, hatColor, bodyMetrics }) {
  const skinColor = '#d39a76';
  const bmi = bodyMetrics.weight / ((bodyMetrics.height / 100) ** 2);
  const heightScale = bodyMetrics.height / 173;
  const widthScale = Math.min(1.25, Math.max(0.78,
    1
    + (bmi - 22.7) * 0.01
    + (bodyMetrics.waist - 78) * 0.0015
    + (bodyMetrics.shoulders - 44) * 0.002
    + (bodyMetrics.hips - 96) * 0.001
    + (bodyMetrics.bodyFat - 22) * 0.0007
    - (bodyMetrics.muscle - 36) * 0.0005
    + (bodyMetrics.complexion - 50) * 0.0006,
  ));

  return (
    <group position={[0, 0, 0]} scale={[widthScale, heightScale, widthScale]}>
      <mesh castShadow position={[0, 2.42, 0]} scale={[0.28, 0.34, 0.25]}>
        <sphereGeometry args={[1, 32, 32]} />
        <meshStandardMaterial color="#d39a76" roughness={0.72} />
      </mesh>
      <mesh castShadow position={[0, 2.62, -0.015]} scale={[0.285, 0.19, 0.26]}>
        <sphereGeometry args={[1, 32, 24]} />
        <meshStandardMaterial color="#302621" roughness={0.9} />
      </mesh>
      <mesh castShadow position={[0, 2.05, 0]}>
        <cylinderGeometry args={[0.105, 0.12, 0.22, 24]} />
        <meshStandardMaterial color="#c98d6a" roughness={0.76} />
      </mesh>
      <mesh castShadow position={[0, 1.47, 0]} scale={[1, 1, 0.78]}>
        <capsuleGeometry args={[0.34, 0.56, 8, 20]} />
        <meshStandardMaterial color={shirtColor || skinColor} roughness={0.82} />
      </mesh>
      <mesh castShadow position={[-0.42, 1.43, 0]} rotation={[0, 0, -0.12]}>
        <capsuleGeometry args={[0.105, 0.66, 8, 16]} />
        <meshStandardMaterial color={shirtColor || skinColor} roughness={0.82} />
      </mesh>
      <mesh castShadow position={[0.42, 1.43, 0]} rotation={[0, 0, 0.12]}>
        <capsuleGeometry args={[0.105, 0.66, 8, 16]} />
        <meshStandardMaterial color={shirtColor || skinColor} roughness={0.82} />
      </mesh>
      <mesh castShadow position={[-0.43, 0.99, 0.005]}>
        <sphereGeometry args={[0.105, 20, 16]} />
        <meshStandardMaterial color="#d39a76" roughness={0.76} />
      </mesh>
      <mesh castShadow position={[0.43, 0.99, 0.005]}>
        <sphereGeometry args={[0.105, 20, 16]} />
        <meshStandardMaterial color="#d39a76" roughness={0.76} />
      </mesh>
      <mesh castShadow position={[0, 0.86, 0]}>
        <cylinderGeometry args={[0.29, 0.25, 0.34, 24]} />
        <meshStandardMaterial color={pantsColor || skinColor} roughness={0.86} />
      </mesh>
      {[-0.15, 0.15].map((x) => (
        <group key={x}>
          <mesh castShadow position={[x, 0.43, 0]}>
            <cylinderGeometry args={[0.145, 0.12, 0.72, 20]} />
            <meshStandardMaterial color={pantsColor || skinColor} roughness={0.86} />
          </mesh>
          {shoesColor && (
            <mesh castShadow position={[x, 0.075, 0.07]}>
              <boxGeometry args={[0.27, 0.14, 0.43]} />
              <meshStandardMaterial color={shoesColor} roughness={0.7} />
            </mesh>
          )}
        </group>
      ))}
      {accessoryColor && (
        <mesh castShadow position={[0, 1.72, 0.285]}>
          <sphereGeometry args={[0.085, 20, 16]} />
          <meshStandardMaterial color={accessoryColor} metalness={0.35} roughness={0.4} />
        </mesh>
      )}
      {hatColor && (
        <>
          <mesh castShadow position={[0, 2.78, 0]}>
            <cylinderGeometry args={[0.24, 0.25, 0.08, 32]} />
            <meshStandardMaterial color={hatColor} roughness={0.8} />
          </mesh>
          <mesh castShadow position={[0, 2.84, -0.02]}>
            <sphereGeometry args={[0.2, 24, 16]} />
            <meshStandardMaterial color={hatColor} roughness={0.8} />
          </mesh>
        </>
      )}
    </group>
  );
}

// En el probador del celular el lienzo mide siempre todo el alto del escenario abierto y el escenario lo recorta (ver
// App.css). Para que el maniquí se vea del mismo tamaño que con un lienzo más bajo se sube el campo de visión en proporción.
const BASE_FOV = 34;

function StudioFraming() {
  const { camera, size, gl } = useThree();
  const applied = useRef('');
  useFrame(() => {
    const page = gl.domElement.closest('.studio-page');
    let fov = BASE_FOV;
    if (page && window.matchMedia('(max-width: 640px)').matches) {
      const baseHeight = Math.min(window.innerWidth * 1.1, 435) + 24 - 74; // alto que tenía el lienzo con el panel abierto
      fov = (2 * Math.atan(Math.tan((BASE_FOV * Math.PI) / 360) * (size.height / baseHeight)) * 180) / Math.PI;
    }
    const key = `${fov.toFixed(3)}|${size.width}|${size.height}`;
    if (applied.current === key) return;
    applied.current = key;
    camera.fov = fov;
    camera.updateProjectionMatrix();
  });
  return null;
}

export default function MannequinCanvas({
  shirtColor,
  pantsColor,
  accessoryColor,
  shoesColor,
  hatColor,
  bodyMetrics,
  lightingMode = 'soft',
  avatarUrl = null,
  garments = [],
  onGarmentLoaded,
}) {
  const lightingPresets = {
    warm: {
      ambient: 1.15,
      key: 2.1,
      fill: 0.75,
      ambientColor: '#fff0d9',
      keyColor: '#ffd69e',
      fillColor: '#f6c982',
    },
    cold: {
      ambient: 1.1,
      key: 2,
      fill: 0.8,
      ambientColor: '#e7f1ff',
      keyColor: '#c9ddff',
      fillColor: '#a5c2ed',
    },
    neutral: {
      ambient: 1.15,
      key: 2.1,
      fill: 0.75,
      ambientColor: '#ffffff',
      keyColor: '#ffffff',
      fillColor: '#ffffff',
    },
  };
  const lighting = lightingPresets[lightingMode] || lightingPresets.neutral;

  return (
    <Canvas
      camera={{ position: [2.5, 3.2, 4.7], fov: 34 }}
      dpr={[1, 1.7]}
      shadows
      gl={{ antialias: true, alpha: true }}
      // Medir con offsetWidth/offsetHeight (no con getBoundingClientRect) y sin re-medir al hacer scroll: con el panel de ropa
      // subido el lienzo lleva transform: scale(), y getBoundingClientRect devolvía el tamaño ya reducido. Al primer scroll
      // el lienzo se encogía dos veces y el maniquí se desplazaba.
      resize={{ scroll: false, offsetSize: true }}
    >
      <StudioFraming />
      <ambientLight color={lighting.ambientColor} intensity={lighting.ambient} />
      <directionalLight castShadow color={lighting.keyColor} intensity={lighting.key} position={[3, 6, 4]} />
      <directionalLight color={lighting.fillColor} intensity={lighting.fill} position={[-4, 3, -2]} />
      {avatarUrl ? (
        <Avatar url={avatarUrl} garments={garments} onGarmentLoaded={onGarmentLoaded} />
      ) : (
      <Mannequin
        accessoryColor={accessoryColor}
        hatColor={hatColor}
        pantsColor={pantsColor}
        shirtColor={shirtColor}
        shoesColor={shoesColor}
        bodyMetrics={bodyMetrics}
      />
      )}
      <ContactShadows position={[0, 0.002, 0]} opacity={0.3} scale={2.8} blur={2.3} far={3.5} />
      <OrbitControls
        enablePan={false}
        minDistance={3.2}
        maxDistance={7.8}
        maxPolarAngle={Math.PI / 2 + 0.06}
        target={[0, 1.42, 0]}
      />
      <Environment preset="city" />
    </Canvas>
  );
}