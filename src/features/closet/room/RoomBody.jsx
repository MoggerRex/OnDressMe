import { Component, Suspense, useMemo, useRef } from 'react';
import { useFrame, useThree } from '@react-three/fiber';
import { useGLTF } from '@react-three/drei';
import * as THREE from 'three';
import { RAILS, RAIL_Y } from './layout';

const DIST = 2.4; // m (mínimo) de la cámara de la vista lejana al body (está parado en el cuarto, frente a la pared que se ve)
const HEIGHT = 1.7; // m: alto si el modelo no viene a escala humana

class SkipOnError extends Component {
  state = { failed: false };
  static getDerivedStateFromError() { return { failed: true }; }
  render() { return this.state.failed ? null : this.props.children; }
}

// El body con los pies en el piso y centrado en su lugar (si viene a otra escala, se deja de alto humano).
function BodyModel({ url, rail, camDist }) {
  const { scene } = useGLTF(url);
  const body = useMemo(() => {
    const root = scene.clone(true);
    const box = new THREE.Box3().setFromObject(root), size = box.getSize(new THREE.Vector3()), c = box.getCenter(new THREE.Vector3());
    const s = size.y > 1 && size.y < 2.4 ? 1 : HEIGHT / (size.y || 1);
    const g = new THREE.Group();
    root.position.set(-c.x * s, -box.min.y * s, -c.z * s);
    root.scale.setScalar(s);
    g.add(root);
    return g;
  }, [scene]);
  const place = useRef();
  const camera = useThree((st) => st.camera);
  const size = useThree((st) => st.size);

  // en la mitad izquierda de la pantalla (a medio camino entre el centro y la orilla izquierda); tan lejos como haga
  // falta para que se vea de pies a cabeza (la cámara está a 1.65 m del piso)
  useFrame(() => {
    const t = Math.tan(THREE.MathUtils.degToRad(camera.fov / 2));
    const d = Math.min(camDist - 0.5, Math.max(DIST, (RAIL_Y - 0.35 + 0.1) / t));
    const half = d * t * (size.width / size.height);
    place.current.position.set(-half / 2, -RAIL_Y, camDist - d);
  });

  const r = RAILS[rail];
  return (
    <group position={[...r.pos]} rotation={[0, r.rotY, 0]}>
      <group ref={place}>
        <primitive object={body} />
      </group>
    </group>
  );
}

// Body de SAM 3D Body parado en el cuarto; solo en la vista lejana. camDist: m de la barra a la cámara en esa vista.
export default function RoomBody({ url, rail, visible, camDist }) {
  if (!url || !visible) return null;
  return (
    <SkipOnError>
      <Suspense fallback={null}>
        <BodyModel url={url} rail={rail} camDist={camDist} />
      </Suspense>
    </SkipOnError>
  );
}
