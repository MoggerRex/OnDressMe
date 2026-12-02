import { Canvas } from '@react-three/fiber';
import { ContactShadows, Environment, OrbitControls } from '@react-three/drei';

function Mannequin({ shirtColor, pantsColor, accessoryColor, shoesColor, hatColor, bodyMetrics }) {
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

export default function MannequinCanvas({
  shirtColor,
  pantsColor,
  accessoryColor,
  shoesColor,
  hatColor,
  bodyMetrics,
  lightingMode = 'soft',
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
    >
      <ambientLight color={lighting.ambientColor} intensity={lighting.ambient} />
      <directionalLight castShadow color={lighting.keyColor} intensity={lighting.key} position={[3, 6, 4]} />
      <directionalLight color={lighting.fillColor} intensity={lighting.fill} position={[-4, 3, -2]} />
      <Mannequin
        accessoryColor={accessoryColor}
        hatColor={hatColor}
        pantsColor={pantsColor}
        shirtColor={shirtColor}
        shoesColor={shoesColor}
        bodyMetrics={bodyMetrics}
      />
      <ContactShadows position={[0, 0.002, 0]} opacity={0.3} scale={2.8} blur={2.3} far={3.5} />
      <OrbitControls
        enablePan={false}
        minDistance={4.2}
        maxDistance={7.8}
        maxPolarAngle={Math.PI / 2 + 0.06}
        target={[0, 1.42, 0]}
      />
      <Environment preset="city" />
    </Canvas>
  );
}